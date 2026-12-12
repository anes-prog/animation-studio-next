"""Strict run manifest and deterministic local DAG identity."""
from dataclasses import dataclass
import hashlib
import json
import re
from .locks import require, StoreError

ID = re.compile(r"[a-z][a-z0-9_-]{0,63}")
SHA = re.compile(r"[a-f0-9]{64}")
STATES = {"pending","running","succeeded","failed","blocked","canceled"}
MAX_NODES = 256
MAX_OUTPUTS = 32
MAX_MANIFEST = 2_000_000
MAX_BYTES = 3 * 1024**3


def identifier(value):
    return isinstance(value,str) and ID.fullmatch(value) is not None


def is_sha(value):
    return isinstance(value,str) and SHA.fullmatch(value) is not None


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()


def decode(raw):
    def pairs(items):
        result={}
        for k,v in items:
            require(k not in result,"DUPLICATE_MANIFEST_KEY")
            result[k]=v
        return result
    def bad(_):
        raise StoreError(7,"INVALID_MANIFEST_NUMBER")
    try:
        require(len(raw)<=MAX_MANIFEST,"MANIFEST_TOO_LARGE")
        return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
    except (ValueError,UnicodeError,RecursionError) as exc:
        raise StoreError(7,"INVALID_MANIFEST_JSON") from exc


@dataclass(frozen=True, slots=True)
class NodeSpec:
    id: str
    input_sha256: str
    dependencies: tuple[str,...] = ()


def ordered(specs):
    require(isinstance(specs,(tuple,list)) and 0<len(specs)<=MAX_NODES,"INVALID_NODE_COUNT",2)
    graph={}
    for s in specs:
        require(isinstance(s,NodeSpec) and identifier(s.id) and is_sha(s.input_sha256)
                and isinstance(s.dependencies,tuple) and len(s.dependencies)<=MAX_NODES
                and all(identifier(d) for d in s.dependencies)
                and len(set(s.dependencies))==len(s.dependencies),"INVALID_NODE_SPEC",2)
        require(s.id not in graph,"DUPLICATE_NODE",2)
        graph[s.id]=s
    require(all(set(s.dependencies)<=graph.keys() for s in graph.values()),"UNKNOWN_DEPENDENCY",2)
    result=[]
    remaining=set(graph)
    while remaining:
        ready=sorted(n for n in remaining if not (set(graph[n].dependencies)&remaining))
        require(bool(ready),"DEPENDENCY_CYCLE",2)
        for n in ready:
            s=graph[n]
            result.append(NodeSpec(s.id,s.input_sha256,tuple(sorted(s.dependencies))))
            remaining.remove(n)
    return tuple(result)


def node_input_digest(*, normalized_input_sha256, schema_sha256, engine_commit, profile_lock_sha256,
                      settings_sha256, seed):
    """Bind relevant per-node inputs to trusted versions, settings and deterministic seed."""
    require(all(is_sha(v) for v in (normalized_input_sha256,schema_sha256,profile_lock_sha256,settings_sha256))
            and isinstance(engine_commit,str) and re.fullmatch(r"[a-f0-9]{40}",engine_commit)
            and type(seed) is int and 0<=seed<=2**32-1,"INVALID_INPUT_IDENTITY",2)
    return digest(encode({"normalized_input":normalized_input_sha256,"schema":schema_sha256,
                          "engine_commit":engine_commit,"profile_lock":profile_lock_sha256,
                          "settings":settings_sha256,"seed":seed}))


def fingerprint(spec, nodes):
    return digest(encode({"input_sha256":spec.input_sha256,
                          "dependencies":{d:{"fingerprint":nodes[d]["fingerprint"],
                                            "outputs":nodes[d]["outputs"]}
                                          for d in spec.dependencies}}))


def entry(spec):
    return {"input_sha256":spec.input_sha256,"dependencies":list(spec.dependencies),
            "state":"pending","fingerprint":None,"outputs":{},"reason":None}


def validate_manifest(data,job_id):
    require(isinstance(data,dict) and set(data)=={"schema_version","job_id","run_id","nodes"},
            "INVALID_MANIFEST")
    require(type(data["schema_version"]) is int and data["schema_version"]==1
            and data["job_id"]==job_id and is_sha(data["run_id"]),"INVALID_MANIFEST_IDENTITY")
    nodes=data["nodes"]
    require(isinstance(nodes,dict) and len(nodes)<=MAX_NODES,"INVALID_MANIFEST_NODES")
    specs=[]
    for n,r in nodes.items():
        require(identifier(n) and isinstance(r,dict) and set(r)==
                {"input_sha256","dependencies","state","fingerprint","outputs","reason"},
                "INVALID_MANIFEST_NODE")
        require(isinstance(r["dependencies"],list) and isinstance(r["state"],str) and r["state"] in STATES
                and (r["fingerprint"] is None or is_sha(r["fingerprint"]))
                and (r["reason"] is None or (isinstance(r["reason"],str) and r["reason"] in {"INTERRUPTED","LOCAL_FAILURE","CANCELED"})),
                "INVALID_MANIFEST_STATE")
        outputs=r["outputs"]
        require(isinstance(outputs,dict) and len(outputs)<=MAX_OUTPUTS,"INVALID_OUTPUTS")
        for name,meta in outputs.items():
            require(identifier(name) and isinstance(meta,dict) and set(meta)=={"sha256","bytes"}
                    and is_sha(meta["sha256"]) and type(meta["bytes"]) is int
                    and 0<=meta["bytes"]<=MAX_BYTES,"INVALID_OUTPUT_METADATA")
        if r["state"]=="succeeded":
            require(r["fingerprint"] is not None and bool(outputs) and r["reason"] is None,
                    "INCOMPLETE_CHECKPOINT")
        else:
            require(not outputs,"UNCOMMITTED_OUTPUT")
        specs.append(NodeSpec(n,r["input_sha256"],tuple(r["dependencies"])))
    if specs:
        ordered(specs)
    return data
