# الدراسة الهندسية لمحركات إنتاج الفيديو والصور والأنيميشن باستخدام Python
تاريخ البحث: 2026-12-11. نسخة Markdown من الدراسة المقدمة في المحادثة، مع تحويل الرسوم التفاعلية إلى وصف ومعادلات وجداول، وإزالة تفاصيل المشروع الخاص. هذه وثيقة بحثية وليست قرار اعتماد إصدارات أو تقرير اختبار أداء.
## 1. الهدف والمنهج
إنشاء فيديو علمي أصلي، لا تركيب صور ثابتة داخل قالب. فصل الحساب العلمي، الرسم، التحريك، الصوت، المزامنة، الترميز والتقييم. التمييز بين الوثائق الرسمية، تصريحات المطورين، الأكواد المنشورة، نتائج الاختبارات الفعلية، والمقترحات التي تحتاج إلى تجربة. نجاح الرندر لا يثبت الجودة. لا يجوز نسخ مشاهد أو أصول غير مرخصة تجارياً.
## 2. القنوات والمشاريع المرجعية
| المرجع | التقنية المعلنة أو المؤكدة | ما ندرسه |
|---|---|---|
| [Lingualin](https://www.youtube.com/@lingualin/shorts) | Python وManim في أعمال محددة؛ [فيديو 20 أبريل 2026](https://www.youtube.com/watch?v=0j22kskU_L8) | المفارقات والشرح المختصر |
| [3Blue1Brown](https://www.youtube.com/@3blue1brown) | ManimGL | التحولات واستمرارية المشهد؛ [شرح العمل](https://www.youtube.com/watch?v=rbu7Zu5X1zI)، [أكواد المشاهد](https://github.com/3b1b/videos) |
| [Artem Kirsanov](https://www.youtube.com/watch?v=yaa13eehgzo) | Manim وأدوات علمية متعددة | فصل الحساب عن العرض؛ [GitHub](https://github.com/ArtemKirsanov) |
| [Reducible](https://github.com/nipunramk/Reducible) | أكواد الأنيميشن المنشورة | تحريك الخوارزميات والشبكات |
| Morphocular وSerpentine Integral | [Morpholib](https://github.com/morpho-matters/morpholib) | التحولات الرياضية |
| [Paul McWhorter](https://www.youtube.com/playlist?list=PLGs0VKk2DiYzGCOzBrMNSWEdd2CIGC0kJ) | VPython | المجسمات والمحاكاة |
| [Elliot Waite](https://github.com/elliotwaite/pycairo-animations) | Pycairo وFFmpeg | توليد الإطارات |
| [HAMY LABS](https://www.youtube.com/watch?v=pDnjLqExT4s) | Pillow | الرسم التوليدي |
لا يثبت تصريح عن فيديو واحد استخدام التقنية في كل فيديو أو الأتمتة الكاملة. لا نعرف محرك التعليق الصوتي لقناة Lingualin. درس المحترفين: تحديد سؤال، كتابة تسلسل منطقي، حساب الحركة، تصميم العناصر والكاميرا، المعاينة منخفضة الدقة، تحسين الجزء المتغير ثم الرندر. [Vector Animations with Python](https://zulko.github.io/blog/2014/09/20/vector-animations-with-python/) مقال قديم لكن مبدأ الرسم بدالة الزمن صالح؛ لا تنسخ واجهاته القديمة.
مراجع أتمتة إضافية للدراسة لا للاعتماد المباشر: [Paper2Video](https://github.com/JoaquinCampo/paper2video)، [Chalkboard](https://github.com/nicglazkov/Chalkboard)، [ManimML](https://github.com/helblazer811/manimml)، [Manim Physics](https://github.com/Matheart/manim-physics)، [Awesome Manim](https://github.com/ManimCommunity/awesome-manim)، [ManimBench](https://github.com/NtrpyDev/manim-bench)، [ManimCode](https://arxiv.org/abs/2611.08294). نجاح الكود أو الرندر في بحث ليس قياساً لجودة الفيديو التحريرية. افحص الترخيص والإصدار والنشاط والتبعيات قبل الدمج.
## 3. تصنيف المكتبات حسب المسؤولية
- الحساب: NumPy، SciPy، SymPy، Pymunk، NetworkX، Shapely.
- الصور والأصول: Pillow، Cairo، Skia، SVG/CairoSVG.
- 2D: Manim، Morpho، Pygame، Matplotlib، ModernGL.
- 3D: Blender، PyVista/VTK، VPython.
- الصوت: Kokoro، Kokoro ONNX، WhisperX، Manim Voiceover (اختياري).
- تجميع وترميز وتحليل: FFmpeg، ffprobe، PyAV، MoviePy، ImageIO، OpenCV.
- توليد اختياري مستقبلي: Diffusers، PyTorch، ComfyUI.
- إدارة التبعيات: uv؛ Docker اختياري.
تبادل بيانات وإطارات وملفات ومواصفات، لا استيراد كل المكتبات في العملية نفسها.
## 4. محركات الأنيميشن
### 4.1 Manim Community
المرشح الأول: Cairo على CPU. [الوثائق](https://docs.manim.community/en/stable/)، [الأمثلة](https://docs.manim.community/en/stable/examples.html)، [آلية الرندر](https://docs.manim.community/en/stable/guides/deep_dive.html).
| الحاجة | API |
|---|---|
| أشكال وهندسة | Circle, Polygon, Rectangle, VMobject, VGroup |
| نصوص ومعادلات | Text, MarkupText, MathTex |
| رسوم علمية | Axes, NumberPlane |
| تحولات | Transform, ReplacementTransform, TransformMatchingTex |
| حركة ومسارات | MoveAlongPath, TracedPath |
| تغيير مستمر | ValueTracker, always_redraw, add_updater |
| تزامن وتسلسل | AnimationGroup, Succession, LaggedStart |
| كاميرا | MovingCameraScene, ThreeDScene, Surface |
تتولى المكتبة تحديث العناصر وحساب الإطارات وتجميع مقاطعها. في Cairo يمكن إعادة استخدام خلفيات ثابتة في بعض الحركات. التخزين المؤقت مفيد، لكنه لا يغني عن التحقق من هوية المدخلات.
```python
from manim import *
import numpy as np

class WaveDemo(Scene):
    def construct(self):
        phase = ValueTracker(0)
        axes = Axes(x_range=[0, 6, 1], y_range=[-2, 2, 1])
        wave = always_redraw(lambda: axes.plot(
            lambda x: np.sin(x - phase.get_value()), color=BLUE))
        self.add(axes, wave)
        self.play(phase.animate.set_value(2 * PI), run_time=6,
                  rate_func=linear)
```
استدعاء مستقل: `manim render --renderer cairo -r 540,960 --fps 30 scenes/wave.py WaveDemo`. عند التصدير العمودي يضبط أيضاً إطار الإحداثيات بنسبة 9:16 وتخطيط العناصر، وليس عدد البكسلات وحده. رفع الدقة بعد قبول المعاينة. Scene.render() ممكن لكن عملية مستقلة أفضل لعزل الإعدادات. المثال تعليمي غير مختبر في المشروع.
**الأخطاء:** always_redraw لكل عنصر يرفع الكلفة؛ تجميع آلاف العناصر بدل كائنات مستقلة؛ عدم تحريك الأب والابن بحركات متعارضة؛ لا مدد wait عشوائية؛ لا خلط CE وGL؛ قياس الحدود أثناء الحركة؛ اختبار Cairo/OpenGL مستقلاً؛ إعادة رندر المشهد المتغير فقط. [Issues](https://github.com/ManimCommunity/manim/issues)، [Discussions](https://github.com/ManimCommunity/manim/discussions)، [r/manim](https://www.reddit.com/r/manim/)، [دليل الأداء](https://docs.manim.community/en/stable/contributing/performance.html). بلاغات المجتمع مرتبطة بإصدارات محددة، لا تفترض استمرارها.
### 4.2 ManimGL
[مستودع 3b1b/manim](https://github.com/3b1b/manim). الاستيراد `from manimlib import *` بخلاف `from manim import *` في CE. مناسب لتجربة OpenGL/3D عند وجود دليل أداء. أكواد الفيديوهات القديمة ليست مضمونة التوافق مع أحدث نسخة. بيئة منفصلة، لا استبدال قبل مقارنة فعلية.
### 4.3 Morpholib
`import morpholib as morpho`. محرك للأشكال، الكاميرات، الطبقات، التحولات، التدرجات والأقنعة. MP4/GIF/PNG بحسب إمكانيات الإصدار وFFmpeg. توثيق محدود واختبارات منصات متفاوتة. [المصدر](https://github.com/morpho-matters/morpholib). مرشح مستقل.
## 5. الحساب والمحاكاة العلمية
### 5.1 NumPy
حساب المواقع والاتجاهات والمصفوفات والألوان والجسيمات بزمن حتمي.
```python
import numpy as np
fps, duration = 30, 6
times = np.arange(fps * duration) / fps
positions = np.column_stack((np.cos(times), np.sin(times)))
```
لا تربط خطوة المحاكاة بسرعة الجهاز. حدد البذرة والوحدات ونقاط العينة.
### 5.2 SciPy
[solve_ivp](https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.solve_ivp.html): المعادلات التفاضلية والاستيفاء، لا تصوّر النتائج على أنها تجربة فعلية.
```python
from scipy.integrate import solve_ivp
import numpy as np
def oscillator(t, state):
    x, velocity = state
    return [velocity, -4.0*x]
times = np.arange(300)/30
result = solve_ivp(oscillator, (0,10), [1.,0.],
                   t_eval=times, rtol=1e-7, atol=1e-9)
if not result.success:
    raise RuntimeError(result.message)
positions = result.y[0]
```
تحقق من المعادلة والوحدات وخطأ التقريب وشروط البداية.
### 5.3 SymPy
```python
import sympy as sp
x = sp.symbols("x")
derivative = sp.diff(x**3 + 2*x, x)
latex_expression = sp.latex(derivative)
```
الحساب الرمزي ثم MathTex؛ لا تمرر تعبيراً غير موثوق إلى eval أو parser تنفيذي، ولا تفترض أن صحة الاشتقاق تثبت الادعاء العلمي.
### 5.4 Pymunk
[الوثائق](https://www.pymunk.org/en/latest/overview.html)، [الدروس](https://www.pymunk.org/en/latest/tutorials.html). الأجسام الصلبة والتصادم والاحتكاك والمفاصل والجاذبية. فصل الفيزياء عن الرسم (Manim أو Pygame أو Skia).
```python
import pymunk
space = pymunk.Space()
space.gravity = (0,-9.81)
body = pymunk.Body(1,0.02)
body.position = (0,4)
shape = pymunk.Circle(body,0.2)
space.add(body,shape)
positions = []
for frame in range(300):
    for substep in range(4):
        space.step(1/120)
    positions.append(tuple(body.position))
```
هذا سقوط وليس ارتداداً؛ أضف أرضية وخصائص التصادم لإنتاج الارتداد. استخدم خطوة ثابتة وميزانية للأجسام. مثال توضيحي في البحث: كرة بمعامل ارتداد 0.68؛ لا تنسب المحاكاة التفاعلية في المحادثة إلى تشغيل Pymunk.
### 5.5 مكتبات مساعدة
NetworkX لعلاقات الشبكات؛ Shapely للعمليات الهندسية؛ لا تجعلها إلزامية لجميع المشاهد.
## 6. إنشاء الصور والأصول البصرية
### 6.1 Pillow
Raster، الأقنعة والنصوص والشفافية والخلفيات والدمج. [ImageDraw](https://pillow.readthedocs.io/en/latest/reference/ImageDraw.html). 
```python
from PIL import Image, ImageDraw, ImageFont
image = Image.new("RGB", (1080,1920), "#101827")
draw = ImageDraw.Draw(image)
draw.ellipse((340,600,740,1000), fill="#38BDF8")
image.save("asset.png")
```
استخدم textbbox لعرض النص الفعلي وخطاً مرخصاً. لا تحول المكتبة إلى قالب إلزامي لكل موضوع.
### 6.2 Pycairo
رسم متجهي بالمسارات والمنحنيات والتحويلات والأقنعة. 
```python
import cairo, math
surface = cairo.ImageSurface(cairo.FORMAT_ARGB32,1080,1920)
ctx = cairo.Context(surface)
ctx.set_source_rgb(.1,.2,.3); ctx.paint()
ctx.set_source_rgb(.2,.8,.9)
ctx.arc(540,960,220,0,2*math.pi); ctx.fill()
surface.write_to_png("frame.png")
```
يمكن حساب الإطار من t وإرساله تدريجياً إلى FFmpeg؛ [مثال pycairo-animations](https://github.com/elliotwaite/pycairo-animations) يستخدم PNG مؤقتة. انتبه لصيغة البكسل والـ stride والشفافية عند النقل.
### 6.3 Skia-Python
[المصدر](https://github.com/skia-python/skia-python). رسم مخصص ومؤثرات وجسيمات في الذاكرة، CPU أو GPU بحسب البيئة.
```python
import skia
surface = skia.Surface(1080,1920)
with surface as canvas:
    canvas.clear(skia.ColorBLACK)
    paint = skia.Paint(Color=skia.ColorCYAN, AntiAlias=True)
    canvas.drawCircle(540,960,220,paint)
surface.makeImageSnapshot().save("frame.png")
```
لا ندعي أنها أسرع من Manim دون مقارنة مشهد ودقة وجودة متكافئة.
### 6.4 SVG وCairoSVG
```python
import cairosvg
cairosvg.svg2png(url="approved_asset.svg",
                 write_to="asset.png",output_width=1080)
```
SVG وصف قابل للتحجيم، CairoSVG محول. افحص SVG داخلياً؛ امنع السكربتات والمراجع الخارجية والمسارات غير المسموحة وXML غير الآمن، ولا تتوقع دعم كل تأثيرات المتصفح. [التوثيق](https://cairosvg.org/documentation/).
### 6.5 المقارنة
Pillow للصور والنص، Cairo للأشكال والمنحنيات، Skia للمؤثرات المخصصة، SVG لتبادل أصول متجهية، Matplotlib للبيانات، Manim للتنظيم الحركي. الوظائف تتداخل لكن الأدوار يجب أن تبقى واضحة.
## 7. الأنيميشن المتخصص
### 7.1 Matplotlib
```python
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
fig, ax = plt.subplots()
line, = ax.plot([0,1],[0,0])
ax.set_ylim(0,2)
def update(frame):
    line.set_ydata([0,frame/60])
    return (line,)
animation = FuncAnimation(fig,update,frames=120,cache_frame_data=False)
animation.save("chart.mp4",writer="ffmpeg",fps=30)
```
تحديث عناصر موجودة، لا إعادة بناء المحاور في كل إطار؛ Agg للرندر دون شاشة. [Animation API](https://matplotlib.org/stable/api/animation_api.html).
### 7.2 Pygame
```python
import pygame
surface = pygame.Surface((1080,1920))
surface.fill((16,24,39))
pygame.draw.circle(surface,(56,189,248),(540,960),80)
pygame.image.save(surface,"frame.png")
```
استخدم Surface في الذاكرة أو إعداد headless مناسب؛ لا تربط زمن الفيديو بوقت الشاشة. [الوثائق](https://www.pygame.org/docs/).
### 7.3 ModernGL
```python
import moderngl
ctx = moderngl.create_context(standalone=True,backend="egl")
```
مثال للواجهة الشائعة 5.x على Linux مع EGL. الإصدارات التجريبية قد تغير الواجهة. افحص سياق OpenGL ودعم المنصة قبل اعتمادها؛ لا تفترض GPU في GitHub أو سرعة software OpenGL. [الوثائق](https://moderngl.readthedocs.io/).
## 8. الأنيميشن ثلاثي الأبعاد
### 8.1 Blender + bpy
[الرندر بسطر الأوامر](https://docs.blender.org/manual/en/latest/advanced/command_line/render.html)، [API](https://docs.blender.org/api/current/).
```bash
blender --background --python render_scene.py
```
```python
import bpy
scene = bpy.context.scene
scene.render.resolution_x = 1080
scene.render.resolution_y = 1920
scene.render.resolution_percentage = 100
scene.render.fps = 30
scene.frame_start, scene.frame_end = 1,180
bpy.ops.render.render(animation=True)
```
استدعاء الرندر لا ينشئ مشهداً متكاملاً؛ يلزم بناء المجسمات والخامات والكاميرا والإضاءة وتحديد مسار وصيغة الإخراج. لا تستخدم Blender لكل مشهد؛ ميزانية للسوائل والجسيمات وذاكرة ووقت. Python المدمج وإصدار Blender يختبران مستقلاً.
### 8.2 PyVista + VTK
[مثال تصدير فيديو](https://docs.pyvista.org/examples/02-plot/movie).
```python
import pyvista as pv
plotter = pv.Plotter(off_screen=True,window_size=(1080,1920))
mesh = pv.Sphere()
plotter.add_mesh(mesh,color="cyan")
plotter.open_movie("scene.mp4",framerate=30)
plotter.show(auto_close=False)
for frame in range(180):
    plotter.camera.azimuth = 2
    plotter.write_frame()
plotter.close()
```
الاستدعاء يوضح التصدير؛ راجع دلالة azimuth في الإصدار المختار وتأكد من وجود حركة كاميرا فعلية. EGL مع VTK الحديثة مرشح عند وجود مكتبات النظام. لا تفترض headless يعمل على كل جهاز؛ اختبر.
### 8.3 VPython
[الوثائق](https://www.glowscript.org/docs/VPythonDocs/index.html)، [المصدر](https://github.com/vpython/vpython-jupyter). مفيدة للمحاكاة التفاعلية، scene.capture() للصور وليس خط فيديو حتمي متكامل. تحتاج آلية التقاط/ترميز وضبط إطار قبل اعتمادها.
## 9. توليد الصور والفيديو بالذكاء الاصطناعي
Text-to-image للخلفيات، image-to-image لتحسين الأصول، image-to-video أو text-to-video لمقاطع واقعية، أدوات توجيه مثل ControlNet. [Diffusers](https://huggingface.co/docs/diffusers/en/using-diffusers/text-img2vid)، PyTorch، ComfyUI. افحص ترخيص النموذج والأوزان والاستخدام التجاري والذاكرة الفعلية. CPU offload يقلل VRAM في بعض الحالات مقابل وقت وRAM. لا تستخدم فيديو مولداً لتأكيد حقيقة علمية أو علاقة رياضية. مسار مستقل مستقبلي، لا متطلب للمحرك الحتمي الأول.
## 10. الصوت والمزامنة
### Kokoro
```python
from kokoro import KPipeline
pipeline = KPipeline(lang_code="a")
results = pipeline("Why does a cold glass sweat?",voice="af_heart",speed=1.0)
```
واجهة تعليمية؛ يجب استهلاك النتائج وتخزين WAV والتوقيتات الفعلية والتحقق من الإصدار. [مصدر pipeline](https://github.com/hexgrad/kokoro/blob/main/kokoro/pipeline.py). توقيت الكلمات مبني على مدد يتنبأ بها النموذج، وليس محاذاة صوتية مستقلة. لا تعتمد صوتاً تجارياً دون مراجعة الحقوق.
### Kokoro ONNX
[المصدر](https://github.com/thewh1teagle/kokoro-onnx). أوزان مضغوطة خفيفة متاحة (ورد في الدراسة نحو 80 MB لبعض النسخ، لا إجمالي التثبيت). مقارنة النص نفسه والجودة والموارد والمحاذاة؛ لا تفترض أنه بديل مكافئ.
### WhisperX
[المصدر](https://github.com/m-bain/whisperX). محاذاة النص والصوت؛ قد تفشل محاذاة بعض الكلمات والأرقام والرموز. وحدة تحقق اختيارية مع حالات مجهولة صريحة، لا تلفيق توقيت.
### Manim Voiceover
[المصدر](https://github.com/ManimCommunity/manim-voiceover)، [الوثائق](https://voiceover.manim.community/). VoiceoverScene وخدمة صوت معتمدة شرط قبل المثال:
```python
with self.voiceover(text="The circle begins to rotate.") as tracker:
    self.play(Rotate(circle,angle=PI),run_time=tracker.duration)
```
Bookmarks لربط أحداث الحركة بالكلمات. مشكلات مبلغ عنها في التزامن والتبعيات؛ تحقق حسب الإصدار. نفضل خطاً زمنياً مستقلاً يصلح لجميع المحركات.
## 11. الخط الزمني والترجمة
30 إطاراً في الثانية و48000 عينة/ثانية تعني 1600 عينة لكل إطار. استخدم أرقام إطارات وعينات صحيحة، واحسب الحدود وفق قاعدة تقريب موحدة، واحتفظ بالصوت الفعلي مرجعاً. تنسيق مسارات narration, simulation, animation, camera, captions. [Motion Canvas](https://motioncanvas.io/docs/) مرجع لفصل الأحداث الزمنية عن كود المشهد رغم أنه TypeScript.
الترجمة: عبارات طبيعية لا تقطيع ميكانيكي بعدد الحروف؛ عرض النص بالبكسل، سرعة القراءة، توقيت النطق، الوقفات، الشاشة الآمنة. لا حذف كلمات أو تمديد الصوت عشوائياً. لا تزعم تطابق النطق من النص والمدة وحدهما.
## 12. الاستدعاء الآلي ومدير التبعيات
AI يحدد القدرات المطلوبة لا أوامر التثبيت. أمثلة: تصادم كرتين -> Pymunk للحساب + Manim للرسم؛ تحويل معادلة -> SymPy + Manim؛ حقل 3D -> NumPy/SciPy + PyVista. سجل معتمد وإصدارات مقفلة لكل منصة. فشل واضح إن كانت القدرة غير متاحة.
```json
{"engine_id":"manim-cairo","capabilities":["geometry","continuous_motion","equation_transform","camera_motion"],"execution":"isolated_subprocess","profile":"math-2d","network_required_during_render":false,"requires_gpu":false,"status":"candidate"}
```
```python
from typing import Protocol
class RenderEngine(Protocol):
    def capabilities(self): ...
    def preflight(self,job): ...
    def prepare(self,scene): ...
    def render(self,scene,timeline): ...
    def validate(self,output): ...
```
واجهات مقترحة لا تنفيذ. Adapter لكل مكتبة. [uv](https://docs.astral.sh/uv/concepts/projects/sync/): `uv sync --locked`، `uv run --locked python worker.py`، ثم `uv run --no-sync python worker.py` لمرحلة التنفيذ المعدة. لا يعني --no-sync منع الشبكة؛ العزل منفصل. برامج النظام Cairo/Pango/FFmpeg/Blender/LaTeX تجهز وتتحقق مستقلاً. Hashes/lockfile، cache قابل للتخلص، Docker اختياري وصور مثبتة digest. لا تثبيت حزم يختارها النموذج عشوائياً.
## 13. محرك إخراج ذكي قابل للتركيب
القوالب الثابتة محدودة؛ توليد Python عشوائياً خطر؛ وصف مشاهد محدد قابل للتركيب أفضل توازن مقترح.
```json
{
  "scene_id":"orbit_explanation","duration_frames":240,
  "objects":[{"id":"center","type":"circle","radius":0.5},{"id":"planet","type":"circle","radius":0.15}],
  "variables":[{"id":"angle","from":0,"to":360}],
  "relationships":[{"type":"orbit","object":"planet","center":"center","angle_variable":"angle","radius":2.5}],
  "events":[{"type":"animate_variable","target":"angle","start_frame":0,"end_frame":240}]
}
```
تصور لعقد مستقبلي لا schema معتمدة؛ وحدات الزوايا والإطار النهائي وميزانية العناصر تحدد صراحة في العقد. عمليات أولية يمكن تركيبها، لا قالب فيديو كامل. تحقق من معرفات فريدة، علاقات صحيحة، نطاقات محدودة، تعارض الحركات، قيم نهائية finite، إحداثيات، زمن وعناصر متغيرة حسب المحتوى.
## 14. واجهة AI Director
Structured Outputs تضمن بنية محددة ضمن دعم النموذج، لا الحقيقة أو قابلية تنفيذ كل علاقة. [وثائق Gemini](https://ai.google.dev/gemini-api/docs/structured-output). سيناريو، حقائق ومصادر، عناصر وعلاقات وحركات، علامات سردية، كاميرا. تحقق محلي ودلالي قبل التنفيذ. حفظ استجابة خاصة قبل التحليل، لا مفاتيح أو نصوص إنتاج في المحرك العام.
HTTP 200 مع JSON غير صالح: حفظ وتشخيص؛ بيانات صحيحة بنيوياً مع مرجع غير موجود: رفض أو إصلاح حتمي موثق دون تغيير المعنى؛ قدرة غير مدعومة: توقف واضح؛ 400: الطلب؛ 401/403: الاعتماد؛ 429: الحصة؛ 503: عدم توفر الخدمة؛ timeout بنتيجة مجهولة: لا تكرر حتى المصالحة؛ تغيير السيناريو: إبطال المراحل التابعة فقط. لا عدد ثابت اعتباطي للمشاهد.
## 15. تركيب الفيديو
### FFmpeg
```bash
ffmpeg -i scene.mp4 -i voice.wav -map 0:v:0 -map 1:a:0 -c:v libx264 -pix_fmt yuv420p -r 30 -c:a aac -ar 48000 -ac 1 output.mp4
```
مثال دمج؛ تحقق من المدد قبل التنفيذ ولا تستعمل -shortest لإخفاء قطع السرد. توحيد مواصفات المقاطع قبل concat، تحقق من SAR/CFR/timestamps وعدد الإطارات، ffprobe وفك ترميز كامل وقياس شدة الصوت بعد AAC. [الوثائق](https://ffmpeg.org/ffmpeg-filters.html).
### MoviePy
```python
from moviepy import VideoFileClip
with VideoFileClip("input.mp4") as clip:
    output = clip.resized(width=1080)
    output.write_videofile("output.mp4")
```
MoviePy 2 تغير عن 1: لا moviepy.editor وواجهات قديمة. [دليل الانتقال](https://zulko.github.io/moviepy/getting_started/updating_to_v2.html). اختياري، لا يكرر FFmpeg بلا حاجة.
### PyAV / ImageIO
ربط مباشر بمكتبات FFmpeg أو قارئ/كاتب إطارات. [PyAV](https://pyav.basswood-io.com/)، [ImageIO](https://imageio.readthedocs.io/). إرسال الإطارات تدريجياً؛ لا تجمع كل الخام في RAM. انتبه pixel format، timestamps، إغلاق الكاتب وفشل العملية.
## 16. الموارد والتخزين
إطار RGB 1080×1920×3 = 6,220,800 bytes (6.22 MB). 65 ثانية ×30 =1950 إطاراً (حوالي 12.13 GB خام)؛ 540×960 يقلل المساحة إلى ربعها. المعادلة: width × height × channels × fps × seconds. ليس حجم MP4. تدفق مباشر أو مقاطع مضغوطة، قياس scratch disk وRSS والوقت وCPU وحجم التبعيات والتنزيلات المؤقتة. [GitHub runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners): مساحة معلنة ليست free disk مضمونة. GitHub-hosted للاستخدام المسموح في التطوير والاختبار فقط، الإنتاج على جهاز محلي أو بيئة مسموحة. لا تثبت جميع المرشحات في كل job. قارن cold/warm cache على Windows وLinux.
## 17. مراقبة الجودة
```python
import cv2
import numpy as np
previous = cv2.imread("frame_001.png")
current = cv2.imread("frame_002.png")
difference = cv2.absdiff(previous,current)
motion_score = np.mean(difference)
```
[Optical flow](https://docs.opencv.org/4.x/d4/dee/tutorial_optical_flow.html). افحص الحركة داخل العنصر المطلوب لا مجرد اختلاف كل الشاشة. لا تعد الضوضاء أو الكاميرا المهتزة حركة تعليمية. افحص حدود العناصر وتداخل النص ومناطق آمنة وإيقاع وانتقالات، معاينة إطارات وحركة كاملة، وقياس موارد.
Rubric مقترح لا نتيجة Benchmark: صحة علمية 20%، علاقة الصورة بالشرح 20%، جودة الحركة 20%، التصميم والوضوح 15%، الصوت والإيقاع 10%، الترجمة والمزامنة 10%، الأصالة والتنوع 5%. الحقوق والدقة العلمية الأساسية وسلامة الملف بوابات إلزامية لا يعوضها مجموع النقاط. لا ادعاء جودة النطق دون استماع كامل. [ManimBench](https://github.com/NtrpyDev/manim-bench)، [ManimCode](https://arxiv.org/abs/2611.08294).
## 18. الأمن والتراخيص
رفض كود Python/أوامر وimports عشوائية من النموذج؛ schema وعمليات معتمدة. تبعيات مقفلة وعزل عملية الرندر بلا أسرار أو شبكة قدر الإمكان. حد RAM/وقت/قرص/عناصر؛ احتواء المسارات؛ منع XML/SVG الضار؛ حفظ ذري وبصمات وتحقق من كل checkpoint. مفاتيح AI وYouTube خارج المحرك العام. لا تخزن إنتاجاً خاصاً في public artifacts. نشر مع موافقة ومعرف idempotency وإيصال فعلي.
ManimCE وManimGL ترخيص MIT للمكتبة، لا يعني أن أكواد فيديوهات [3Blue1Brown](https://github.com/3b1b/videos) مرخصة للاستخدام التجاري؛ راجع CC BY-NC-SA للمشاهد وأي شروط خاصة. تحقق من ترخيص كل أصل وخط ونموذج وأوزان وصوت وتبعية وإصدار. لا تعيد تسمية حقوق تجريبية كحقوق إنتاج.
## 19. الهندسة المقترحة
طبقة تحكم خاصة: البحث والتحقق من الحقائق -> المخرج الذكي -> plan validator / job queue. محرك عام قابل لإعادة الاستخدام: registry & selector -> environment/resource manager -> الحساب والأصول و2D/3D والصوت -> unified timeline / scene compiler -> render workers & checkpoints -> visual quality & FFmpeg. التنفيذ الفعلي في بيئة مسموحة، نواتج الإنتاج والتوثيق والحقوق في تخزين خاص -> ناشر خاص بعد الموافقة. لا يلزم أن تتوافر كل المكتبات في عملية واحدة. عقد المدخلات والمخرجات يفصل المستودعين.
## 20. مصفوفة الاختيار الأولية
| المكتبة | الدور | القرار البحثي |
|---|---|---|
| ManimCE | الأنيميشن الرئيسي | أول تجربة |
| NumPy | حسابات وحركة | أساسي |
| SciPy | محاكاة علمية | حسب الحاجة |
| SymPy | حساب رمزي | حسب الحاجة |
| Pymunk | فيزياء الأجسام الصلبة | أولوية |
| Pillow | صور وأصول | أساسي |
| Pycairo | رسم متجهي | أساسي أو تبعية |
| Skia-Python | رسم مخصص | مقارنة أداء |
| Matplotlib | بيانات | حسب الحاجة |
| Pygame | محاكاة مرئية | مرشح |
| ModernGL | تسريع | متقدم |
| Morpholib | تحولات | مرشح |
| ManimGL | OpenGL | مرشح |
| PyVista | تصور 3D | توسعة |
| Blender | 3D | توسعة |
| VPython | محاكاة تعليمية | بحث |
| Kokoro | صوت | مرشح مثبت سابقاً من حيث المبدأ، مراجعة مستقلة |
| Kokoro ONNX | بديل صوت | مقارنة |
| WhisperX | محاذاة | حسب الحاجة |
| Manim Voiceover | تزامن | اختياري |
| FFmpeg/ffprobe | ترميز وتحقيق | أساسي |
| PyAV | إطارات | مرشح |
| MoviePy | تركيب | اختياري |
| OpenCV | جودة | أولوية |
| Diffusers | توليد صور وفيديو | مسار مستقل |
| uv | إدارة بيئات | مرشح أول |
لا إصدارات معتمدة بعد؛ لا تثبيت جماعي أو ادعاء توافق.
## 21. خطة البحث قبل البرمجة ومخرجات المراحل
R01 توافق وإصدارات وتراخيص؛ R02 تحليل أكواد المشاريع المرجعية؛ R03 عقد المشاهد والعمليات؛ R04 معايير الجودة والموارد. ثم N01 مدير المحركات، N02 أنيميشن أصلي 15–20 ثانية، N03 تثبيت آلي، N04 صوت وترجمة وخط زمني، N05 مدير ومترجم، N06 فيديو متكامل 60–80 ثانية، N07 توسعة، N08 تشغيل آلي محلي لمجموعة متنوعة، N09 نشر خاص ثم جدولة بعد اعتماد. هذه توصيات وليست تعديلاً تلقائياً للخطة الرسمية.
تجارب متنوعة: برهان هندسي بتحويل الأشكال، بندول مزدوج محسوب، تكاثف بجزيئات مرسومة مع وصف أنها schematic، حقل 3D وكاميرا. نفس الواجهة دون إعادة كتابة محرك لكل موضوع. استخدم عينات وموارد محددة، قارن المرئيات وتحقق علمياً. لا نسخ صور القنوات.
## 22. فهرس المصادر وحدود البحث
روابط الوثائق والاستدعاءات والأكواد موزعة أعلاه. مراجع إضافية: [Manim configuration](https://docs.manim.community/en/stable/guides/configuration.html)، [Blender Artists](https://blenderartists.org/)، [Awesome Manim](https://github.com/ManimCommunity/awesome-manim)، [SciPy](https://scipy.org/)، [NumPy](https://numpy.org/)، [SymPy](https://www.sympy.org/)، [NetworkX](https://networkx.org/)، [Shapely](https://shapely.readthedocs.io/).
المراجعة استندت إلى الوثائق والكود المصدري لعدد من المكتبات والمستودعات والمواد المفهرسة من YouTube والمدونات ونقاشات المطورين. ليست حصر كل الإنترنت، ولا مشاهدة كاملة لجميع الفيديوهات أو تدقيق كل سطر في جميع المشاريع. الأمثلة توضيحية ولم تخضع كلها لاختبار التشغيل؛ راجع API والإصدار والمنصة والترخيص قبل التنفيذ. لا مقارنة أداء عملية لجميع المكتبات. لا توجد قياسات جديدة أو طلبات API أو تشغيل Actions نتيجة هذا الرفع. لا يعتبر نشر الوثيقة إكمال R01–R04 أو N01.


## ملحق منظومة المتصفح وJavaScript — 2026-12-12
[دراسة Three.js وInkworks ومحركات الرندر داخل المتصفح](BROWSER_RENDERING_RESEARCH.md). ملحق بحثي يكمل نطاق Python الأصلي؛ جميع الخيارات الجديدة مرشحة غير مؤهلة، والخطة التنفيذية الحالية دون تغيير.
