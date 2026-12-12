# ملحق البحث الهندسي — محركات JavaScript والرندر داخل المتصفح
تاريخ المراجعة: 2026-12-12. يكمل دراسة ANIMATION_ENGINE_RESEARCH.md المؤرخة 2026-12-11، ولا يستبدل نتائجها أو يغير العقد أو ميزانية التشغيل أو ترتيب TASKS.json. الحالة: بحث مرجعي ومقترح تأهيل، وليس اختيار محرك أو اختبار أداء. المرحلة التنفيذية الحالية N04.02 بعد نجاح N04.01.

## 1. سبب الملحق ومنهج الإثبات
البحث الأصلي كان محدد النطاق بـPython، ولم يقارن Three.js أو أدوات الشرح الهندسي الجديدة. المطلوب ليس إضافة أكبر عدد من المكتبات، بل تحديد ما ينقص المشاهد العلمية: المجسمات، المقاطع الداخلية، الحركة الهندسية، حركة الكاميرا، الرسوم المعلوماتية، والتصدير الآلي المتزامن. نفرق بين مكتبة رندر، أداة تأليف، مهارة لوكيل، وأداة التقاط. نقارن على المشهد نفسه وبالميزانية نفسها. الدليل الحالي هو وثائق upstream، README ومواصفات SKILL/API المحددة أدناه، لا تشغيل الأكواد. بعض ملفات التنفيذ الخام لم تُسترجع؛ مراجعة commit محدد والكود الكامل شرط قبل التثبيت. لا نقيس سرعة من النجوم أو عروض المطور.

## 2. مصفوفة الخيارات
| المرشح | دوره المناسب | وضع الترخيص الأولي | أهم عقبة في مشروعنا | القرار البحثي |
|---|---|---|---|---|
| Three.js | رندر 3D للآليات والمجالات والجزيئات، تحكم بالكاميرا | MIT، مراجعة LICENSE للإصدار | WebGL2/GPU أو مسار برمجي آمن؛ تسجيل إطار صريح | أولوية المقارنة مع PyVista/Blender |
| Inkworks | مرجع تأليف آلية هندسية وأسلوب الرسم والمقاطع الداخلية | MIT معلن، Three.js المضمّن MIT | مهارة تولّد كود JS، ليست محركًا عامًا معتمدًا أو محلل فيزياء | دراسة المكونات وإعادة تنفيذ الأنماط بعقدنا |
| Open 3D Skills | تفكيك، تسجيل، اختبارات المتصفح، إخراج عروض المنتجات | MIT معلن | أدوات منفصلة وواجهات تفاعلية؛ بعض المهارات تحتاج خدمات AI خارجية | frame-capture/exploded-view/site-check فقط مرشحة أولًا |
| Playwright | تشغيل المتصفح والتقاط لقطات والتحقق | Apache-2.0، مراجعة مكونات المتصفح | تثبيت Chromium/WebKit والحجم والعمليات الفرعية | طبقة اختبار/التقاط لا محرك هندسي |
| Babylon.js | بديل محرك 3D شامل | Apache-2.0 مبدئي | NullEngine ليس رندر بكسلات؛ مسار الرسم الحقيقي يحتاج إثبات | يؤجل إذا أثبت Three.js كفاية |
| React Three Fiber | غلاف React فوق Three.js | MIT مبدئي | React، جدولة الإطارات، تحميل الأصول، توافق الإصدار | لا يضاف أولًا لمشهد هندسي بسيط |
| Motion Canvas | تأليف 2D تسلسلي على Canvas ومزامنة | MIT مبدئي، مراجعة الحزم | تنفيذ التصدير الآلي بلا واجهة وتحميل الخطوط | مرجع تصميم، مقارنة عند حاجة 2D محددة |
| Remotion | تأليف فيديو React قائم على رقم الإطار | شروط ترخيص خاصة تتغير حسب الاستخدام | فحص ترخيص الأتمتة والإصدار، Chromium والتبعيات | ممنوع اعتماد مدفوع دون موافقة؛ لا حاجة الآن |
| Cinematic Skill | تخطيط سرد بصري وأسلوب مونتاج مبني على كود | مراجعة LICENSE قبل نسخ شيء | حدود الموثوقية/الحقوق والأصول الخارجية | مرجع إخراج لا تبعية تشغيل |
| Manim / PyVista / Blender | المسارات الأصلية: رياضيات / حقول / 3D | كما في البحث السابق | اختلاف قدرة الرسم والأجهزة والتكلفة | Manim يبقى المعتمد للتطوير؛ الباقي مرشح |

تلك الأولويات نوعية لا درجات سرعة. لا مساواة بين جودة الرسم وجمال المخرجات أو الصحة العلمية. الترخيص المبدئي ليس تصريحًا بإعادة توزيع أمثلة أو نماذج أو خطوط.

## 3. Inkworks: ما يؤخذ وما يرفض
المصدر الرسمي: https://github.com/Moh4696/inkworks-skill
وثيقة المهارة: https://raw.githubusercontent.com/Moh4696/inkworks-skill/main/skills/inkworks/SKILL.md
عقد الآلية: https://raw.githubusercontent.com/Moh4696/inkworks-skill/main/skills/inkworks/references/mechanism-api.md
المسارات الموثقة: kit/js/kit.js للعرض، kit/js/sheet.js للحالة والواجهة، kit/js/mechanisms/starter.js وengine.js وpump.js، kit/tools/record.py وsmoke.py وshoot.py وengine_sound.py. مواصفة الواجهة تصف Three.js r169 مضمنًا؛ لا نخلطه مع نسخة npm حديثة تلقائيًا. بنية الآلية تبني الهندسة مرة واحدة عبر build(kit, api)، ثم تحدث الوضع في pose(theta, dt, state). زاوية القيادة، مراحل الدورة، الحدود المتغيرة والحالات التراكمية عناصر مفيدة. الطبقات الشفافة، الإشارات البصرية، وتمييز المرحلة بأسلوب متسق مرجع جمالي. واجهة window.__sheet تتيح التحكم في الحالة، لكنها ليست عقد مشروعنا ولا إثبات أن التسجيل 30fps يدعم جميع الحركات. سجل README يصف أدوات WebKit وFFmpeg، وتصدير 60fps؛ يلزم قياس وإعادة تصميم مسار التصدير 30fps دون تخطي الإطارات عشوائيًا. لا نثبت المهارة عالميًا أو نشغل install.sh أو نسمح لها باستدعاء النموذج لتوليد سكربت قابل للتنفيذ مباشرة.

مهم: وظائف الحالة التراكمية قد تتغير بحسب مسار الزمن. لا يكفي ضبط theta لتصحيح خزان هواء يزداد ضغطه، أو جزيئات تتحرك على مسارات. إما دالة مطلقة في رقم الإطار أو محاكاة بخطوة ثابتة وسجل حالة كامل، مع إعادة تشغيل موثقة عند الرجوع. نراجع ترتيب العمليات وقوانين الحركة ونطاق الأبعاد والملصقات. لا نستخدم رسوم محرك/pump upstream كفيديو أصلي للمشروع. المراجع الحية ليست مراجعة سطر بسطر؛ ملفات kit.js وrecord.py وlessons.md لم تُسترجع في هذه الجلسة، لذلك لا ندعي تدقيق تنفيذها.

## 4. Three.js: واجهة التنفيذ المقترحة
https://threejs.org/manual/pages/creating-a-scene
https://threejs.org/docs/pages/WebGLRenderer
https://threejs.org/manual/pages/webgpurenderer
Scene + PerspectiveCamera أو OrthographicCamera + Mesh/BufferGeometry + خامة + إضاءة. تثبيت الإصدار في package-lock.json وNode والمتصفح في profile منفصل. استخدام WebGLRenderer في أول اختبار؛ WebGPU مرشح منفصل إذا برهنت المنصة. لا نعتمد على render loop tied to wall time. مثال أصلي تعليمي غير منفذ:

```js
// scene, renderer, camera and rotor are constructed by trusted adapter.
// Validate frame integer in [0, frames) before invoking.
function renderFrame(frame, frames) {
  const theta = 2 * Math.PI * frame / frames;
  rotor.rotation.z = theta;
  // evaluate each object's absolute transform from validated parameters
  scene.updateMatrixWorld(true);
  renderer.render(scene, camera);
  return { frame, theta };
}
```

للآلية slider-crank ذات طول ذراع r وطول وصلة L>r:
x(theta) = r*cos(theta) + sqrt(L^2-r^2*sin(theta)^2).
تختبر الصيغة بشكل مستقل عند 0 وpi وعند نقاط وسيطة؛ المسافة بين مفاصل الوصلة ثابتة L. عرض القيم الميكانيكية بوحدات معلنة، وتبسيط الشكل دون تغيير الوظيفة. المحاكاة المتقدمة لا تستخدم معادلة لا تنطبق على الآلية. للحقول العلمية نحتفظ بقيم NumPy/SciPy الموثقة كبيانات، ولا نخترع حقلًا من الخامة/اللون. نختبر محور وإشارة الكاميرا وإسقاط نقاط المرجع إلى البكسلات. واجهات 3D والعقد الموسع لا تعتمد حتى ADR.

### أخطاء يجب تفاديها
- إعادة إنشاء Geometry/Material لكل إطار بدل تحديث transforms؛ تسرب الذاكرة، وعدم dispose عند الإنهاء.
- استيراد CDN في الرندر؛ تحميل الخطوط والخامات متأخرًا؛ انتظار رسم فعلي لا مجرد DOM ready.
- اختلاف devicePixelRatio عن حجم التصدير؛ canvas CSS scaling؛ رسم 1080 من لقطة 540.
- توقيت requestAnimationFrame/Date.now أو rand غير مثبت. يجب أن تكون نتيجة frame seek محددة من رقم الإطار.
- ظلال وإضاءة شفافة وإسقاط خطوط غير مستقرة، ترتيب شفاف خاطئ، z-fighting، خطوط خلفية غير مقصودة.
- لا نخفي الخلل عبر مضاعفة fps أو ضغط الفيديو؛ تحقق من الإطار قبل encode.
- لا تعتبر Three.js محرك محاكاة هندسية أو CAD صالح للتصنيع.

## 5. أدوات الالتقاط والتأليف
Open 3D Skills: https://github.com/Moh4696/open-3d-skills . وثائق المشروع تعرض وحدات مستقلة threejs-scene، exploded-view، render-reel، site-check، frame-capture، وعدة وحدات تحتاج أصولًا توليدية. نقتصر في المقارنة على المسارات التي لا تحتاج خدمة خارجية. آلية الساعة الافتراضية المعلنة مفيدة لتسجيل الواجهات؛ نفضل واجهة renderFrame ذات رقم إطار واضح بدل محاكاة النقر والتمرير في عامل الإنتاج. ملفات SKILL التفصيلية لـframe-capture وexploded-view لم تُسترجع؛ يلزم قراءتها قبل اختيار التنفيذ.
Playwright: https://playwright.dev/docs/screenshots و https://playwright.dev/docs/api/class-page . تشغيل نسخة متصفح مثبتة، viewport ثابت، deviceScaleFactor=1، محتوى محلي فقط، انتظار readiness صريح، منع requests غير المعتمدة، أخطاء console/pageerror تحجب النتيجة، استدعاء page.evaluate لوظيفة موثوقة. لا يضمن screenshot استقرار WebGL أو ساعة المحاكاة. اقتراح capture: await page.evaluate(i=>window.renderFrame(i), frame)، ثم screenshot PNG وإرسال البكسلات إلى FFmpeg؛ تحقق من مقاس كل لقطة، رقمها، التسلسل، وعدم تكرار لقطة بلا سبب. لا تحفظ كل الإطارات في الذاكرة. رندر DOM+canvas مهم للملصقات؛ إذا كان المطلوب canvas فقط، نقارن readPixels مع screenshot، مع مراعاة انقلاب محور Y وتزامن GPU وإدارة اللون.

React Three Fiber: https://r3f.docs.pmnd.rs/api/hooks — التحكم اليدوي عبر frameloop='never' وadvance، مع مراجعة وحدات الزمن في إصدار مثبت. لا تحتاج المشاهد الأولى React إذا نجح Three.js الخام.
Babylon: https://doc.babylonjs.com/typedoc/classes/_babylonjs_core.NullEngine — محرك بدون رسم فعلي؛ صالح لفحص الحالة وليس دليل رندر فيديو.
Motion Canvas: https://motioncanvas.io/docs/flow/ و https://motioncanvas.io/docs/rendering/video/ . مولدات TypeScript تصف تسلسل الأنيميشن، ومصدر FFmpeg للتصدير. نأخذ منه تنظيم التسلسل؛ لا نفترض CLI headless من وثيقة تصدير عبر محرر.
Remotion: https://www.remotion.dev/docs/renderer/render-frames و https://www.remotion.dev/docs/passing-props و https://www.remotion.dev/docs/terms و https://www.remotion.dev/docs/license/faq . Composition وselectComposition وrenderMedia/renderFrames تتيح إخراج فيديو قائمًا على الإطار. الشروط الحالية تفرق بين تراخيص وطرق أتمتة. مراجعة شروط الإصدار والاستخدام الخاص قبل أي قرار؛ لا نقول مجاني بلا قيد. ليس مطلوبًا لإخراج PNG إلى FFmpeg.
Cinematic Skill: https://github.com/Moh4696/cinematic-skill/blob/main/skills/cinematic-film/SKILL.md — مرجع إضافي لتخطيط اللقطات والتكوين والسرد، لا اعتماد runtime أو استنساخ تصميم قنوات أخرى.

## 6. حدود الأمن والموارد
Chromium SwiftShader: https://chromium.googlesource.com/chromium/src/+/HEAD/docs/gpu/swiftshader.md . مسار GPU البرمجي قد يتطلب قبولًا لمخاطر أمنية، فلا نضيف --enable-unsafe-swiftshader أو --no-sandbox لتجاوز الفشل تلقائيًا. preflight يسجل المتصفح الفعلي، renderer/adapter، context، الذاكرة، السعة، عدد الأنوية؛ يرفض مسار غير مؤهل. تشغيل محتوى محلي موثوق فقط، لا HTML/JS أو shader يولده Gemini بحرية، لا eval، dynamic import من job، CDN أو تحميل npm أثناء الرندر. عامل مستقل بلا مفاتيح، بحد زمني، شجرة عمليات محدودة، وملفات مملوكة. منع URL خارجي في Playwright ليس بديلًا عن عزل الشبكة عند توفره. قفل Node وحزم npm ونزول browser revision وتجزئة الملفات أثناء setup. نموذج الخط وGLB والأنسجة يحتاج provenance وترخيص وبصمة. أي تغييرات عقد/ميزانية أو تخفيف sandbox تحتاج قرارًا مسبقًا.

لا قياسات مثبتة لحجم Chromium أو كلفة الرندر على خادم CI هنا؛ نقيس cold/warm، browser binaries/cache/node_modules، RSS لشجرة Node/Browser/FFmpeg، scratch ووقت الإطار والإجمالي. السقف التطويري الحالي 2 GiB setup، 180s للرندر، 2 GiB RSS و3 GiB scratch و2 CPU، ولا يوسع بصمت. هذه حدود مرجعية من ملف ميزانية math-2d، لا تصريح لإنتاج 3D. raw RGBA 540*960*4*450 = 933120000 bytes (~890 MiB) و1080*1920*4*450 = 3732480000 (~3.48 GiB) قبل ملفات أخرى؛ لذلك stream لا stack. لا ترفع نموذجًا أو browser إلى Git. احتفظ بتقارير وعينات مختارة في Artifacts.

## 7. مسار مقارنة حقيقي مقترح قبل N07.03
أ. اختبار 60 إطارًا/2s: مشهد أصلي بسيط، نفس الكاميرا والألوان والهندسة ونقاط المرجع، GPU preflight، لا شبكة. فشل context/ميزانية => BLOCKED لا اختيار fallback غير معتمد.
ب. اختبار 450 إطارًا/15s عند 540x960 و30fps: آلية slider-crank بمقطع شفاف، ثلاثة مراحل تفسيرية، لقطات أصلية. قارِن Three.js الخام مع مسار Blender/PyVista بحسب المهمة. Inkworks مرجع تصميم فوق Three.js وليس منافسًا مستقلًا على مستوى renderer. اختبار إعادة seek 0,149,299,449,149؛ مطابقة الحالة العددية، وقياس البكسلات المعلنة؛ لا ادعاء تطابق bitwise بين الأجهزة. سجل تكرار فعلي للقطات في نفس البيئة. قياس 1080x1920 فقط إذا سمحت الموارد.
ج. معيار media: 450 frames، CFR 30/1، exact PTS، H264 yuv420p SAR1:1، full decode، قياس العلامات الهندسية بوحدات مناسبة وحد خطأ موثق خاص بالمشهد. قياس الأجزاء المتحركة ووضوح التسميات والمقطع الداخلي على الهاتف؛ مراجعة بشرية كاملة. لا تتحول الموافقة على عينة هندسية إلى اعتماد كل المحركات.
د. تكامل مبدئي: canonical job -> trusted compiler -> fixed sample/frame timeline -> adapter -> frame stream -> FFmpeg -> RunStore/hash/provenance -> QA. نفس عقد الصوت 48kHz (1600 samples/frame)، لا يغير N04.02. بعد إثبات الحاجة والتجربة وADR معتمد، نضيف profile/capabilities وتوثيق الفشل والحدود. لا اعتماد مبكر للنسخة، ولا زيادة الميزانية، ولا خلط مشاريع أخرى.

## 8. ترتيب العمل والقرار الحالي
1. إكمال N04.02 ثم N04.03 وN04.04 حسب الخطة الحالية.
2. عند الحاجة إلى 3D، إجراء مقارنة واحدة بين محرك متصفح مناسب ومسار أصلي، وقراءة كاملة للكود المصدري عند SHA ثابت (خصوصًا record.py وkit.js وexploded-view وframe-capture). هذا الملحق يزيل نقص البحث الأولي، ولا يغلق تأهيل المحركات الجديدة.
3. اتخاذ قرار منفصل مبني على الدليل: إذا نجح Three.js ضمن الموارد وبجودة مناسبة، اقتراح ADR لإضافته كمسار 3D في N07.03. Inkworks وOpen 3D Skills مصادر أفكار ومكونات محددة فقط، لا تغيير العقد أو نسخ workflow عالمي. إذا لم ينجح، نثبت السبب ونحافظ على المسار السابق.
4. Motion Canvas وRemotion وBabylon/R3F تؤجل حتى وجود حاجة لا يغطيها المسار المختار.
النتيجة الحالية: CANDIDATE_RESEARCH_ONLY. لا تثبيت، لا رندر، لا اختبار أداء، لا طلب Gemini، لا تعديل للمهام المعتمدة أو ترقية إصدار. لا يدعي الملحق حصر كل المشاريع أو تدقيق ملفات تعذر الوصول إليها.
