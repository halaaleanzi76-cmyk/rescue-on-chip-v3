"""Build the Arabic (index.html) and English (index-en.html) explainers from src.html.

Inlines the two DSA crops as data URIs and fills the per-language page text.
"""
import base64
import pathlib

here = pathlib.Path(__file__).parent
src = (here / 'src.html').read_text(encoding='utf-8')
for key, name in [('{{DSA_REAL}}', 'dsa-real.jpg'), ('{{DSA_SYNTH}}', 'dsa-synth.jpg')]:
    src = src.replace(key, 'data:image/jpeg;base64,' + base64.b64encode((here / name).read_bytes()).decode())

LANGS = {
    'index.html': {
        'LANG': 'ar', 'DIR': 'rtl', 'TITLE': 'Rescue-on-Chip Explained',
        'H1': '<span>Rescue-on-Chip</span>: العرض الشامل',
        'LEAD': 'عرض متحرك ومروي يشرح المنصة كاملة: من صورة القسطرة إلى النتيجة بدرجة ثقة، ثم التوأم الرقمي والرقاقة وتصميم 2×2، وأخيراً الأدلة.',
        'NOTE': 'أرقام الرقاقة وتصميم 2×2 والطرق الثلاث محسوبة من محرك المنصة نفسه (الإصدار bench-1.0.2) بإعداداته الافتراضية، وهي محاكاة وليست قياساً مخبرياً. نتائج المرضى من الاختبارات المسجلة مسبقاً على قاعدة AmTICIS المنشورة (مركز واحد).',
    },
    'index-en.html': {
        'LANG': 'en', 'DIR': 'ltr', 'TITLE': 'Rescue-on-Chip Walkthrough',
        'H1': '<span>Rescue-on-Chip</span>: the full walkthrough',
        'LEAD': 'An animated, narrated walkthrough of the whole platform: from the angiogram to a confidence-graded result, then the digital twin, the chip and the 2×2 design, and finally the evidence.',
        'NOTE': 'Chip, 2×2 and switching numbers are computed by the platform\'s own engine (version bench-1.0.2) at its default settings; they are simulation, not lab measurements. Patient results come from pre-registered tests on the published AmTICIS dataset (single centre).',
    },
}
for out, vals in LANGS.items():
    page = src
    for k, v in vals.items():
        page = page.replace('{{' + k + '}}', v)
    assert '{{' not in page, out
    page = page.replace('<meta name="claude:viewport-fit-sides" content="cover">\n', '')  # local files carry no Claude markup
    (here / out).write_text(page, encoding='utf-8')
    print('ok', out, len(page))
