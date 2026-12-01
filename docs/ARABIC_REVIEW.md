# Arabic strings to review (v4 evidence-and-engine work)

Every Arabic string that is new or changed on this branch compared with `origin/main` (6b6b844, before this work), generated from the message files.
The Arabic was written during this change and has not been read by a native speaker. Placeholders in braces, such as `{n}`, are filled in at run time and must stay unchanged.

Total: 72 strings.

## Scientific Validation page (/validation)

| Location | Status | English | Arabic |
|---|---|---|---|
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.R` | new | R · Regression against the previous build | R · الانحدار مقارنةً بالإصدار السابق |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Rd` | new | Do this build’s outputs match the stored previous build? | هل تطابق مخرجات هذا الإصدار الإصدارَ السابق المخزَّن؟ |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.evidenceMissing` | new | EVIDENCE MISSING | ملفات الأدلة غير متاحة |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.cached` | new | Executed by this server at {t} and served from its cache for code fingerprint {fp}. Any change to the engines, the test suite or the evidence files voids the cache and the suite runs again. | نفّذها هذا الخادم في {t}، وتُعرض من ذاكرته المؤقتة الخاصة ببصمة الشيفرة {fp}. وأي تغيير في المحركات أو مجموعة الاختبارات أو ملفات الأدلة يُبطل الذاكرة المؤقتة فتُشغَّل المجموعة من جديد. |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.fresh` | new | Executed by this server just now (code fingerprint {fp}). | نفّذها هذا الخادم الآن (بصمة الشيفرة {fp}). |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Btitle` | new | B · Comparison with independent published measurements | B · المقارنة بقياسات منشورة مستقلة |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bsummary` | new | {p} of {n} pre-registered comparisons pass. Each study recomputes another group’s published laboratory measurements with the unchanged engine and no fitted parameter. This project performed no new experiment. | نجحت {p} من {n} مقارنات مسجّلة مسبقًا. تعيد كل دراسة حساب قياسات مخبرية نشرتها مجموعة أخرى، بالمحرك دون تعديل ودون أي معامل مُعايَر. ولم يُجرِ هذا المشروع أي تجربة جديدة. |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bscope` | new | Scope: only the flow law of a single straight channel has been compared with measurements. Flow distribution in branched networks, dead-volume washout, the permeability tracer and the prescribed pressure transients are not validated against measured data: no suitable measured dataset was available. | النطاق: لم يُقارَن بالقياسات إلا قانون الجريان في قناة مستقيمة واحدة. أما توزيع الجريان في الشبكات المتفرعة، والغسل في الحجم الميت، ومتتبِّع النفاذية، والتغيرات العابرة المفروضة في الضغط، فلم يُتحقَّق منها مقابل بيانات مقاسة، إذ لم تتوافر مجموعة بيانات مقاسة مناسبة. |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bstudy.S1` | new | Poiseuille (1846): glass capillary, water | بوازوي (1846): أنبوب شعري زجاجي، ماء |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bstudy.S2` | new | Büker et al. (2026): rigid {w} × {h} µm square microchannel, water | بوكر وآخرون (2026): قناة دقيقة مربعة صلبة {w} × {h} ميكرومتر، ماء |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bcol.test` | new | Test | الاختبار |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bcol.what` | new | What was compared | ما الذي قورن |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bcol.tol` | new | Pre-registered tolerance | الحد المسجّل مسبقًا |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bcol.err` | new | Measured error | الخطأ المقيس |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bcol.verdict` | new | Verdict | الحكم |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bwhat.S1-a` | new | {n} raw efflux runs of tube A at {T} °C ({p} mm Hg): predicted vs measured flow | {n} قياسات خام لتدفق الأنبوب A عند {T} °م ({p} مم زئبق): الجريان المتوقَّع مقابل المقيس |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bwhat.S1-b` | new | Poiseuille’s constant K″ at {T} °C, pooled over his tubes (not blind: the value was seen before pre-registration) | ثابت بوازوي K″ عند {T} °م، مجمَّعًا من أنابيبه (ليس اختبارًا أعمى: اطُّلع على القيمة قبل التسجيل المسبق) |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bwhat.S1-c` | new | Poiseuille’s fitted temperature law K″(T), {a}–{b} °C, {n} temperatures | قانون بوازوي المُوفَّق لدرجة الحرارة K″(T)، من {a} إلى {b} °م، {n} درجات حرارة |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bwhat.S2-M1` | new | Hydraulic resistance, square channel entered as a circle of radius D_h/2 = {r} µm | المقاومة الهيدروليكية، مع إدخال القناة المربعة كدائرة نصف قطرها D_h/2 = {r} ميكرومتر |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bwhat.S2-M2` | new | Hydraulic resistance, square channel entered as a circle of equal area, radius {r} µm | المقاومة الهيدروليكية، مع إدخال القناة المربعة كدائرة مساوية لها في المساحة، نصف قطرها {r} ميكرومتر |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Btol.all` | new | every \|e\| ≤ {u} and \|bias\| ≤ {u} | \|e\| ≤ {u} · \|ē\| ≤ {u} |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Btol.one` | new | \|e\| ≤ {u} | \|e\| ≤ {u} |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Btol.max` | new | max \|e\| ≤ {u} | max \|e\| ≤ {u} |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Btol.En` | new | En ≤ 1 for {s} | En ≤ 1 ({s}) |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Berr.bias` | new | bias {b} | ē = {b} |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Berr.max` | new | max \|e\| {m} | max \|e\| = {m} |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bnotation` | new | e: relative error of the engine against the measurement; bias: mean of e; En: normalised error \|model − measured\| / combined expanded uncertainty. | e: الخطأ النسبي للمحرك مقارنةً بالقياس؛ ē: متوسط e (الانحياز)؛ max \|e\|: أكبر قيمة مطلقة لـ e؛ En: الخطأ المُطبَّع، أي \|النموذج − المقيس\| مقسومًا على الارتياب الموسَّع المركّب. |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bprotocol` | new | Protocol written and hashed before any engine run: {p} | كُتب البروتوكول وحُسبت بصمته قبل أي تشغيل للمحرك: {p} |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bcause` | new | Why it fails: a model-form limitation, not a numerical bug. The pre-registered test entered the square channel through the circular-tube formula, and a circular-tube formula cannot represent a square duct (square-duct fRe {sq} against {circ} for a circle). The measurements are sound: the exact rectangular-duct formula agrees with them ({ref}). | سبب الإخفاق: قيد في صيغة النموذج، وليس خللًا عدديًا. أدخل الاختبارُ المسجّل مسبقًا القناةَ المربعة عبر صيغة الأنبوب الدائري، وهذه الصيغة لا تمثّل مجرى مربعًا (fRe للمجرى المربع {sq} مقابل {circ} للدائرة). أما القياسات فسليمة: الصيغة الدقيقة للمجرى المستطيل تتوافق معها ({ref}). |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bverif` | new | Supporting verification, not evidence of agreement with experiments: {p}/{n} analytic series, parallel and bridge-network checks pass (worst relative error {w}). | تحقق داعم، وليس دليلًا على التوافق مع التجارب: نجحت {p}/{n} من الفحوص التحليلية للتوصيل على التوالي والتوازي وشبكة الجسر (أسوأ خطأ نسبي {w}). |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.BintegrityOk` | new | Read from the evidence files on the server; all {n} match their recorded SHA-256 checksums. | قُرئت من ملفات الأدلة على الخادم، وتطابق جميعها ({n}) بصمات SHA-256 المسجّلة. |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.BintegrityBad` | new | Warning: these evidence files do not match their recorded checksums: {f}. Category B is marked FAIL until this is resolved. | تحذير: ملفات الأدلة التالية لا تطابق بصماتها المسجّلة: {f}. وتُعدّ الفئة B فاشلة إلى أن يُعالَج ذلك. |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Binconsistent` | new | Warning: a verdict stored in the evidence files disagrees with its own numbers. Category B is marked FAIL. | تحذير: حكمٌ مخزَّن في ملفات الأدلة يخالف أرقامه نفسها، وتُعدّ الفئة B فاشلة. |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Rtitle` | new | R · Regression against the previous build | R · الانحدار مقارنةً بالإصدار السابق |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Rstatement` | new | This build’s engine outputs are compared with a stored snapshot of the previous build (benchmarks/v4_baseline.json) to a relative 1e-9. This is a check against an earlier build, not a check of the mathematics (that is category A), and it depends on the environment: a mismatch in Python, library versions or platform means a different build environment, not a mathematical error. | تُقارَن مخرجات المحرك في هذا الإصدار بلقطة مخزَّنة من الإصدار السابق (benchmarks/v4_baseline.json) بدقة نسبية 1e-9. وهذا فحص مقابل إصدار سابق، وليس فحصًا للرياضيات (فذلك هو الفئة A)، ويتوقف على البيئة: فعدم التطابق في إصدار بايثون أو إصدارات المكتبات أو المنصة يعني بيئة بناء مختلفة، لا خطأً رياضيًا. |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.baselineEnv` | new | Engine-regression baseline produced with {base}. This server runs {now}. | أُنتج خط الأساس لفحص انحدار المحرك باستخدام {base}. ويعمل هذا الخادم على {now}. |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.baselineEnvMatch` | new | Python, library versions and platform match. | إصدار بايثون وإصدارات المكتبات والمنصة متطابقة. |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.baselineEnvMismatch` | new | Mismatch in {k}: the regression check compares across different environments, so a failure there may come from the environment rather than the code. | عدم تطابق في {k}: يقارن فحص الانحدار بين بيئات مختلفة، فقد يعود الإخفاق فيه إلى البيئة لا إلى الشيفرة. |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.Bindependent` | new | This is the independent evidence: every error is at most {max}, against a pre-registered limit of {u}, with no fitted parameter. | هذا هو الدليل المستقل: لا يتجاوز أي خطأ {max}، مقابل حدّ مسجّل مسبقًا قدره {u}، ودون أي معامل مُعايَر. |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.BindependentRaw` | new | This is the independent evidence: the raw tube-A points are off by {lo}–{hi}, and the largest error in any of the three tests is {max}, against a pre-registered limit of {u}, with no fitted parameter. | هذا هو الدليل المستقل: يتراوح خطأ القياسات الخام للأنبوب A بين {lo} و{hi}، وأكبر خطأ في الاختبارات الثلاثة {max}، مقابل حدّ مسجّل مسبقًا قدره {u}، ودون أي معامل مُعايَر. |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.BengTitle` | new | Engine improvement, not validation evidence | تحسين في المحرك، وليس دليل تحقق |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.BengBody` | new | Because {study} failed, a rectangular cross-section was added to the engine. Running the {study} channel through it ({id}, post-hoc) falls within the tolerance {study} used (En ≤ 1): | لأن {study} فشلت، أُضيف إلى المحرك مقطع مستطيل. وعند تمرير قناة {study} عبره ({id}، تحليل لاحق) تقع النتيجة ضمن الحدّ الذي استخدمته {study} (En ≤ 1): |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.BengBodyFail` | new | Because {study} failed, a rectangular cross-section was added to the engine. Running the {study} channel through it ({id}, post-hoc) stays outside the tolerance {study} used (En ≤ 1): | لأن {study} فشلت، أُضيف إلى المحرك مقطع مستطيل. وعند تمرير قناة {study} عبره ({id}، تحليل لاحق) تبقى النتيجة خارج الحدّ الذي استخدمته {study} (En ≤ 1): |
| artifacts/rescue-lab/src/lib/messages/site.ts · `val.BengWhy` | new | Why this does not count: the reference {study} was compared against is now the same formula the engine uses, so this agreement is not independent evidence. It was not pre-registered, and it does not contribute to category B, which stays at {p} of {n}. Improving the model is not the same as validating it. | لماذا لا يُحتسب هذا: المرجع الذي قورنت به {study} صار هو الصيغة نفسها التي يستخدمها المحرك، فهذا التوافق ليس دليلًا مستقلًا. ولم يُسجَّل مسبقًا، ولا يُسهم في الفئة B التي تبقى عند {p} من {n}. فتحسين النموذج ليس هو التحقق من صحته. |

## Experiment configuration form (Research Simulation /lab and Results /analysis)

| Location | Status | English | Arabic |
|---|---|---|---|
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.viscosity_mpas.plasma.label` | new | Plasma viscosity | لزوجة البلازما |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.viscosity_mpas.plasma.hint` | new | Plasma, not whole blood: the correction adds the red-cell contribution itself | البلازما وليس الدم الكامل: يضيف التصحيح إسهام خلايا الدم الحمراء بنفسه |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.use_fahraeus_lindqvist.label` | new | Fåhræus–Lindqvist blood viscosity | لزوجة الدم وفق فاريوس–ليندكفيست |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.use_fahraeus_lindqvist.hint` | new | Off: constant viscosity as entered. On: apparent blood viscosity from each tube’s diameter and the haematocrit (Pries 1992, in vitro). | إيقاف: لزوجة ثابتة كما أُدخلت. تشغيل: لزوجة الدم الظاهرية من قطر كل أنبوب ونسبة الهيماتوكريت (Pries 1992، في المختبر). |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.use_fahraeus_lindqvist.false` | new | Off | إيقاف |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.use_fahraeus_lindqvist.true` | new | On | تشغيل |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.hematocrit.label` | new | Haematocrit | الهيماتوكريت |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.hematocrit.hint` | new | Discharge haematocrit H_D | هيماتوكريت التصريف H_D |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.cross_section.label` | new | Channel cross-section | مقطع القناة |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.cross_section.hint` | new | Circular: Hagen–Poiseuille. Rectangular: exact laminar duct resistance for width × height. | دائري: معادلة هاغن–بوازوي. مستطيل: المقاومة الدقيقة للجريان الطبقي في مجرى بعرض × ارتفاع. |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.cross_section.circular` | new | Circular | دائري |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.cross_section.rectangular` | new | Rectangular | مستطيل |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.channel_width_um.label` | new | Channel width | عرض القناة |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.channel_width_um.hint` | new | Rectangular channel width | عرض القناة المستطيلة |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.channel_height_um.label` | new | Channel height | ارتفاع القناة |
| artifacts/rescue-lab/src/lib/messages/fields.ts · `field.channel_height_um.hint` | new | Rectangular channel height | ارتفاع القناة المستطيلة |

## Research Simulation (/lab): live readouts and component inspector

| Location | Status | English | Arabic |
|---|---|---|---|
| artifacts/rescue-lab/src/lib/messages/lab.ts · `m.viscosityApparent` | new | Apparent viscosity μ_app | اللزوجة الظاهرية μ_app |
| artifacts/rescue-lab/src/lib/messages/lab.ts · `m.q.viscosityApparent` | new | Apparent viscosity | اللزوجة الظاهرية |
| artifacts/rescue-lab/src/lib/messages/lab.ts · `in.r.plasmaViscosity` | new | Plasma viscosity | لزوجة البلازما |
| artifacts/rescue-lab/src/lib/messages/lab.ts · `in.r.hematocrit` | new | Haematocrit | الهيماتوكريت |
| artifacts/rescue-lab/src/lib/messages/lab.ts · `in.r.crossSection` | new | Cross-section | المقطع |
| artifacts/rescue-lab/src/lib/messages/lab.ts · `in.r.rectSize` | new | rectangular {w} × {h} µm (exact duct resistance; drawn as the equivalent tube) | مستطيل {w} × {h} ميكرومتر (مقاومة المجرى الدقيقة؛ يُرسم كأنبوب مكافئ) |

## Engine sentences and algorithm names (run assumptions, warnings, visualization notes, model names; shown wherever they are displayed)

| Location | Status | English | Arabic |
|---|---|---|---|
| artifacts/rescue-lab/src/lib/messages/engine.ts (keyed by the English text) | new | Fåhræus–Lindqvist option: viscosity is plasma viscosity × the relative apparent viscosity of a red-cell suspension in a tube of each channel's own diameter at the given discharge haematocrit (Pries et al. 1992, in-vitro glass-tube fit). Steady flow, uniform haematocrit; no phase separation at bifurcations, no endothelial surface layer, no plasma skimming. | خيار فاريوس–ليندكفيست: اللزوجة هي لزوجة البلازما مضروبة في اللزوجة الظاهرية النسبية لمعلّق خلايا الدم الحمراء في أنبوب بقطر كل قناة، عند هيماتوكريت التصريف المُدخل (Pries وآخرون 1992، توفيق لبيانات أنابيب زجاجية في المختبر). يُفترض جريان مستقر وهيماتوكريت منتظم، دون انفصال طوري عند التفرعات، ودون طبقة سطح بطانية، ودون قشط البلازما. |
| artifacts/rescue-lab/src/lib/messages/engine.ts (keyed by the English text) | new | Rectangular channels: exact steady laminar resistance of a straight rigid w × h duct (Fourier series, Bruus 2008), identical parallel channels; incompressible Newtonian fluid, no slip. Width and height scale together under chip variability and narrowing. Wall shear is the perimeter average ΔP·D_h/(4L); Reynolds number uses the hydraulic diameter. The tracer exchange area is all four walls. Not an RBC/capillary or thrombotic model. | قنوات مستطيلة: المقاومة الدقيقة للجريان الطبقي المستقر في مجرى مستقيم صلب بعرض w وارتفاع h (متسلسلة فورييه، Bruus 2008)، وقنوات متوازية متطابقة؛ مائع نيوتوني غير قابل للانضغاط، دون انزلاق. يتغيّر العرض والارتفاع معًا مع تباين الرقائق والتضيّق. إجهاد القص الجداري هو المتوسط على المحيط ΔP·D_h/(4L)، ويُحسب رقم رينولدز بالقطر الهيدروليكي. ومساحة تبادل المتتبِّع هي الجدران الأربعة. ليس نموذجًا لخلايا الدم الحمراء أو الشعيرات أو الخثار. |
| artifacts/rescue-lab/src/lib/messages/engine.ts (keyed by the English text) | new | Rectangular channels: flow, mean speed (Q/(N·w·h)) and perimeter-averaged wall shear use the exact duct resistance. The 3D view, the parabolic profile and the centreline speed 2ū are drawn for a circular tube of the same hydraulic diameter; they illustrate, and do not reproduce, the rectangular velocity field. | قنوات مستطيلة: يُحسب الجريان ومتوسط السرعة (Q/(N·w·h)) وإجهاد القص الجداري المتوسط على المحيط من المقاومة الدقيقة للمجرى. أما العرض ثلاثي الأبعاد والمقطع المكافئ للسرعة وسرعة المحور 2ū فتُرسم لأنبوب دائري له القطر الهيدروليكي نفسه؛ وهي توضيح لا يعيد إنتاج حقل السرعة في المجرى المستطيل. |
| artifacts/rescue-lab/src/lib/messages/engine.ts (keyed by the English text) | new | Fåhræus–Lindqvist correction evaluated outside the 3.3–1978 µm diameter range of its fit; apparent viscosity there is an extrapolation. | حُسب تصحيح فاريوس–ليندكفيست خارج نطاق القطر الذي وُفِّق عليه (3.3–1978 ميكرومتر)، فاللزوجة الظاهرية هناك استقراء. |
| artifacts/rescue-lab/src/lib/messages/engine.ts (keyed by the English text) | new | extra_trees | الأشجار العشوائية القصوى (extra trees) |
| artifacts/rescue-lab/src/lib/messages/engine.ts (keyed by the English text) | new | extra trees | الأشجار العشوائية القصوى (extra trees) |
