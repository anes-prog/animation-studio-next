"""N01.04 local content-addressed checkpoint store; trusted caller only."""
from copy import deepcopy
import hashlib
import os
from pathlib import Path
import uuid

from .locks import JobLock, StoreError, require, plain
from .manifest import (MAX_BYTES, MAX_MANIFEST, MAX_OUTPUTS, NodeSpec, decode,
                       digest, encode, entry, fingerprint, identifier, ordered,
                       validate_manifest)


def sync_directory(path):
    if os.name == "posix":
        fd=os.open(path,os.O_RDONLY | getattr(os,"O_DIRECTORY",0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def atomic_write(path, raw):
    """Same-directory exclusive staging and fsync; abandoned stages are retained."""
    if path.exists() or path.is_symlink():
        plain(path)
    tmp=path.parent/(".stage-"+uuid.uuid4().hex)
    with tmp.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp,path)
    sync_directory(path.parent)


class RunStore:
    """One job directory under an explicitly trusted, existing local root.

    Use as a context manager. OS lock is held throughout every read/write.
    No worker, external API, retry callback or user path is executed here.
    """
    def __init__(self, root, job_id, *, create=False):
        require(identifier(job_id),"INVALID_JOB_ID",2)
        self.root=Path(root).absolute()
        self.job_id=job_id
        self.directory=self.root/("job-"+job_id)
        self.objects=self.directory/"objects"
        self.manifest=self.directory/"manifest.json"
        self.create=create
        self.lock=None
        self._data=None

    def __enter__(self):
        require(self.lock is None,"STORE_ALREADY_OPEN",8)
        plain(self.root,directory=True)
        if self.create:
            try:
                self.directory.mkdir(mode=0o700)
                sync_directory(self.root)
            except FileExistsError as exc:
                raise StoreError(8,"JOB_ALREADY_EXISTS") from exc
        plain(self.directory,directory=True)
        if not self.create:
            # Do not create a lock in an arbitrary existing uninitialized directory.
            try:
                plain(self.objects,directory=True)
                plain(self.manifest)
            except OSError as exc:
                raise StoreError(7,"UNINITIALIZED_JOB_DIRECTORY") from exc
        lock=JobLock(self.directory/"job.lock")
        lock.__enter__()
        self.lock=lock
        try:
            if self.create:
                self.objects.mkdir(mode=0o700)
                self._save({"schema_version":1,"job_id":self.job_id,
                            "run_id":uuid.uuid4().hex+uuid.uuid4().hex,"nodes":{}})
                self.create=False
            else:
                plain(self.objects,directory=True)
                plain(self.manifest)
                with self.manifest.open("rb") as stream:
                    self._data=validate_manifest(decode(stream.read(MAX_MANIFEST+1)),self.job_id)
            self.verify()
            return self
        except BaseException:
            self.__exit__(None,None,None)
            raise

    def __exit__(self,*_):
        self._data=None
        if self.lock is not None:
            self.lock.__exit__(None,None,None)
            self.lock=None

    def _active(self):
        require(self.lock is not None and self.lock.fd is not None,"STORE_NOT_LOCKED",8)

    def _save(self,data):
        self._active()
        validate_manifest(data,self.job_id)
        raw=encode(data)
        require(len(raw)<=MAX_MANIFEST,"MANIFEST_TOO_LARGE",5)
        atomic_write(self.manifest,raw)
        self._data=data

    def snapshot(self):
        self._active()
        return deepcopy(self._data)

    def _verify_blob(self,meta):
        path=self.objects/meta["sha256"]
        try:
            plain(self.objects,directory=True)
            s=plain(path)
            require(s.st_size==meta["bytes"],"ARTIFACT_SIZE_MISMATCH")
            h=hashlib.sha256()
            count=0
            with path.open("rb") as stream:
                for chunk in iter(lambda:stream.read(1024*1024),b""):
                    count+=len(chunk)
                    require(count<=meta["bytes"],"ARTIFACT_SIZE_MISMATCH")
                    h.update(chunk)
            require(count==meta["bytes"] and h.hexdigest()==meta["sha256"],"ARTIFACT_HASH_MISMATCH")
        except OSError as exc:
            raise StoreError(7,"ARTIFACT_MISSING_OR_UNREADABLE") from exc

    def verify(self):
        self._active()
        nodes=self._data["nodes"]
        specs=tuple(NodeSpec(n,r["input_sha256"],tuple(r["dependencies"])) for n,r in nodes.items())
        for spec in ordered(specs) if specs else ():
            r=nodes[spec.id]
            if r["state"]=="succeeded":
                require(all(nodes[d]["state"]=="succeeded" for d in spec.dependencies),
                        "CHECKPOINT_UPSTREAM_INCOMPLETE")
                require(r["fingerprint"]==fingerprint(spec,nodes),"CHECKPOINT_FINGERPRINT_MISMATCH")
                for meta in r["outputs"].values():
                    self._verify_blob(meta)
        return {"run_id":self._data["run_id"],"succeeded":sum(r["state"]=="succeeded" for r in nodes.values()),
                "nodes":len(nodes),"scope":"checkpoint_integrity_only"}

    def output_path(self,node_id,name):
        """Return a verified owned content-addressed path to a trusted local consumer."""
        self.verify()
        r=self._node(self._data,node_id)
        require(r["state"]=="succeeded" and identifier(name) and name in r["outputs"],
                "OUTPUT_NOT_COMMITTED",7)
        return self.objects/r["outputs"][name]["sha256"]

    def recover(self):
        """Mark interrupted local work failed; never automatically rerun anything."""
        self.verify()
        data=self.snapshot()
        interrupted=[]
        for n,r in data["nodes"].items():
            if r["state"]=="running":
                r.update(state="failed",outputs={},reason="INTERRUPTED")
                interrupted.append(n)
        if interrupted:
            self._save(data)
        return tuple(sorted(interrupted))

    def reconcile(self,specs):
        """Retain exact unchanged successful nodes; invalidate changed descendants.

        Caller must hash all relevant normalized inputs, code, profile lock,
        settings and seed per node, not whole job for each scene.
        """
        self.verify()
        plan=ordered(specs)
        old=self._data["nodes"]
        require(not any(r["state"]=="running" for r in old.values()),"RECOVER_RUNNING_FIRST",8)
        new={}
        reused=[]
        invalidated=[]
        for spec in plan:
            previous=old.get(spec.id)
            if (previous is not None and previous["state"]=="succeeded"
                and previous["input_sha256"]==spec.input_sha256
                and previous["dependencies"]==list(spec.dependencies)
                and all(new[d]["state"]=="succeeded" for d in spec.dependencies)
                and previous["fingerprint"]==fingerprint(spec,new)):
                new[spec.id]=deepcopy(previous)
                reused.append(spec.id)
            else:
                new[spec.id]=entry(spec)
                if previous is not None and previous["state"]=="succeeded":
                    invalidated.append(spec.id)
                elif (previous is not None and previous["state"] in {"failed","blocked","canceled"}
                      and previous["input_sha256"]==spec.input_sha256
                      and previous["dependencies"]==list(spec.dependencies)):
                    # Preserve failure state. Local retry needs explicit start flag.
                    new[spec.id]=deepcopy(previous)
        removed=sorted(set(old)-set(new))
        data=self.snapshot()
        data["nodes"]=new
        self._save(data)
        return {"reused":tuple(reused),"invalidated":tuple(invalidated),"removed":tuple(removed),
                "pending":tuple(n for n,r in new.items() if r["state"]=="pending")}

    def _node(self,data,node_id):
        require(identifier(node_id) and node_id in data["nodes"],"UNKNOWN_NODE",2)
        return data["nodes"][node_id]

    def start(self,node_id,*,retry_local=False):
        self.verify()
        data=self.snapshot()
        r=self._node(data,node_id)
        require(r["state"]=="pending" or (retry_local is True and r["state"] in {"failed","canceled","blocked"}),
                "NODE_NOT_PENDING",8)
        require(not any(n["state"]=="running" for n in data["nodes"].values()),"LOCAL_WORK_ALREADY_RUNNING",8)
        require(all(data["nodes"][d]["state"]=="succeeded" for d in r["dependencies"]),
                "UPSTREAM_NOT_COMPLETE",8)
        spec=NodeSpec(node_id,r["input_sha256"],tuple(r["dependencies"]))
        r.update(state="running",fingerprint=fingerprint(spec,data["nodes"]),outputs={},reason=None)
        self._save(data)

    def finish_failure(self,node_id,*,canceled=False):
        data=self.snapshot()
        r=self._node(data,node_id)
        require(r["state"]=="running","NODE_NOT_RUNNING",8)
        r.update(state="canceled" if canceled else "failed",outputs={},
                 reason="CANCELED" if canceled else "LOCAL_FAILURE")
        self._save(data)

    def commit(self,node_id,outputs):
        """Commit trusted local output bytes. Media streaming/quality is a later gate."""
        self.verify()
        data=self.snapshot()
        r=self._node(data,node_id)
        require(r["state"]=="running","NODE_NOT_RUNNING",8)
        require(isinstance(outputs,dict) and 0<len(outputs)<=MAX_OUTPUTS
                and all(identifier(n) and isinstance(v,bytes) for n,v in outputs.items()),
                "INVALID_OUTPUT_BYTES",2)
        require(sum(len(v) for v in outputs.values())<=MAX_BYTES,"OUTPUT_BYTE_BUDGET",5)
        plain(self.objects,directory=True)
        metadata={}
        for name,value in sorted(outputs.items()):
            h=digest(value)
            path=self.objects/h
            meta={"sha256":h,"bytes":len(value)}
            if not path.exists() and not path.is_symlink():
                atomic_write(path,value)
            self._verify_blob(meta)
            metadata[name]=meta
        # Artifacts are durable before the only completion marker is replaced.
        r.update(state="succeeded",outputs=metadata,reason=None)
        self._save(data)
        return deepcopy(metadata)
