"""First-pass topic tagging with a trilingual keyword taxonomy.
Replace or refine later with LLM tagging; the output schema stays the same."""
import json, re, sys, collections

A = json.load(open(sys.argv[1], encoding='utf-8'))
out = sys.argv[2]

def norm(s):
    s = re.sub(r'[ً-ٰٟۖ-ۭـ]', '', s)   # harakat, tatweel
    s = re.sub(r'[إأآٱ]', 'ا', s)
    s = s.replace('ى', 'ي').replace('ی', 'ي').replace('ے', 'ي').replace('ۓ', 'ي')
    s = s.replace('ة', 'ه').replace('ہ', 'ه').replace('ۀ', 'ه').replace('ھ', 'ه')
    s = s.replace('ک', 'ك').replace('ڪ', 'ك')
    return s.lower()

CATS = {
 'quran': ('Qur’an & Tafsir', 'القرآن والتفسير', 'قرآن و تفسیر',
   ['quran', 'qur’an', "qur'an", 'tafsir', 'surat', 'surah', 'sura ', 'ayah', 'verse', 'القران', 'تفسير', 'سوره', 'سورة', 'اية', 'ايات', 'قران', 'آیت', 'تدبر', 'al `imran', 'al-baqara', 'فراهي', 'نظم القران']),
 'hadith': ('Hadith & Sunnah', 'الحديث والسنة', 'حدیث و سنت',
   ['hadith', 'ḥadīth', 'sunnah', 'bukhari', 'muslim’s sahih', 'tirmidhi', 'sunan', 'muwatta', 'isnad', 'narrator', 'حديث', 'الحديث', 'البخاري', 'مسلم', 'الترمذي', 'سنن', 'الموطا', 'اسناد', 'الاسناد', 'رواه', 'سنت', 'محدث', 'المحدثين', 'الجرح والتعديل']),
 'fiqh': ('Fiqh & Rulings', 'الفقه والأحكام', 'فقہ و احکام',
   ['fiqh', 'ruling', 'halal', 'haram', 'permissible', 'madhhab', 'hanafi', 'shafi', 'zakat', 'prayer', 'salah', 'fasting', 'فقه', 'الفقه', 'حكم', 'احكام', 'حلال', 'حرام', 'مذهب', 'الحنفي', 'الزكاه', 'صلاه', 'الصلاه', 'نماز', 'روزه', 'شرعي', 'فتوي', 'مسئله', 'مساله', 'اجتهاد', 'تقليد']),
 'aqidah': ('Belief & Theology', 'العقيدة والفكر', 'عقیدہ و فکر',
   ['aqidah', 'creed', 'theology', 'tawhid', 'belief', 'kalam', 'ash`ari', 'atheism', 'عقيده', 'العقيده', 'توحيد', 'التوحيد', 'الكلام', 'ايمان', 'الايمان', 'الحاد', 'معرفه الرب', 'كلامي', 'فكر', 'وفكر']),
 'seerah': ('Seerah & History', 'السيرة والتاريخ', 'سیرت و تاریخ',
   ['seerah', 'sira', 'prophet’s life', 'history', 'companions', 'sahaba', 'caliph', 'ottoman', 'abbasid', 'umayyad', 'سيره', 'السيره', 'تاريخ', 'التاريخ', 'الصحابه', 'صحابه', 'الخلافه', 'العثماني']),
 'scholars': ('Scholars & Obituaries', 'أعلام وتراجم', 'علماء و تذکرے',
   ['passed away', 'obituary', 'death of', 'biography', 'muhaddithat', 'his life', 'وفاه', 'رحمه الله', 'تذكره', 'ترجمه', 'العلامه', 'انتقال', 'مرحوم', 'سوانح', 'شبلي', 'الامام']),
 'travel': ('Travel Diaries', 'الرحلات', 'سفرنامے',
   ['journey', 'travel', 'trip to', 'visit to', 'umrah', 'hajj', 'رحله', 'رحلتي', 'العمره', 'الحج', 'سفر', 'سفرنامه', 'زياره']),
 'spirituality': ('Spirituality & Character', 'التزكية والأخلاق', 'تزکیہ و اخلاق',
   ['heart', 'sincerity', 'patience', 'gratitude', 'repentance', 'humility', 'remembrance', 'dhikr', 'taqwa', 'ikhlas', 'character', 'manners', 'adab', 'ramadan', 'reminder', 'تزكيه', 'اخلاق', 'الاخلاق', 'اخلاص', 'الصبر', 'صبر', 'شكر', 'توبه', 'تواضع', 'ذكر', 'تقوي', 'القلب', 'دل', 'ادب', 'رمضان', 'تذكير']),
 'family': ('Women, Family & Society', 'المرأة والأسرة والمجتمع', 'خواتین، خاندان و معاشرہ',
   ['women', 'woman', 'marriage', 'husband', 'wife', 'children', 'parents', 'family', 'divorce', 'society', 'مراه', 'المراه', 'النساء', 'نساء', 'الزواج', 'زواج', 'الاسره', 'طلاق', 'الوالدين', 'خواتين', 'عورت', 'شادي', 'نكاح', 'بچوں', 'والدين', 'معاشره', 'المجتمع']),
 'education': ('Knowledge & Education', 'العلم والتعليم', 'علم و تعلیم',
   ['education', 'student', 'teacher', 'madrasa', 'curriculum', 'seminary', 'learning', 'scholarship', 'knowledge', 'علم', 'العلم', 'طلب العلم', 'تعليم', 'التعليم', 'الطلاب', 'طلبه', 'مدارس', 'مدرسه', 'نصاب', 'ندوه العلماء', 'مطالعه', 'استاذ']),
 'language': ('Arabic Language & Literature', 'اللغة والأدب', 'زبان و ادب',
   ['arabic language', 'grammar', 'nahw', 'balagha', 'poetry', 'poem', 'literature', 'اللغه العربيه', 'العربيه', 'النحو', 'البلاغه', 'الشعر', 'شعر', 'الادب', 'ادب', 'زبان', 'اردو']),
 'contemporary': ('Ummah & Current Affairs', 'قضايا الأمة المعاصرة', 'امت اور عصری مسائل',
   ['palestine', 'gaza', 'aqsa', 'west', 'modern', 'secular', 'politics', 'muslims in', 'فلسطين', 'غزه', 'الاقصي', 'الغرب', 'المعاصر', 'السياسه', 'مغرب', 'سياست', 'جديد', 'هندوستان']),
 'events': ('Courses & Announcements', 'الدورات والإعلانات', 'کورسز و اعلانات',
   ['course', 'register', 'enrol', 'join us', 'live', 'webinar', 'zoom', 'retreat', 'programme', 'program', 'institute', 'bookstore', 'available now', 'session', 'دوره', 'التسجيل', 'محاضره', 'درس', 'اعلان', 'كورس', 'پروگرام']),
}

counts = collections.Counter()
for a in A:
    title = norm(a['title'])
    body = norm(a['text'][:2000])
    scores = {}
    for k, (*_, kws) in CATS.items():
        s = 0
        for kw in kws:
            kw = norm(kw)
            pat = r'(?<![\w])' + re.escape(kw)
            s += 4 * len(re.findall(pat, title)) + min(len(re.findall(pat, body)), 4)
        if s:
            scores[k] = s
    ranked = sorted(scores.items(), key=lambda x: -x[1])
    cats = [k for k, s in ranked[:2] if s >= 3 and s >= ranked[0][1] * 0.45]
    if a['chars'] < 120:
        cats = []
    a['cats'] = cats
    # kind
    t = a['text'].strip()
    if a['chars'] >= 400:
        a['kind'] = 'article'
    elif re.fullmatch(r'(https?://\S+\s*)+', t) or re.fullmatch(r'(Photo|Video|File|Voice message) from .*', t) or not t:
        a['kind'] = 'media'
    else:
        a['kind'] = 'note'
    for c in cats: counts[c] += 1

json.dump(A, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
json.dump({k: v[:3] for k, v in CATS.items()}, open(out.replace('.json', '_cats.json'), 'w', encoding='utf-8'), ensure_ascii=False)
print(counts.most_common())
print(collections.Counter(a['kind'] for a in A))
print('articles untagged:', sum(1 for a in A if a['kind'] == 'article' and not a['cats']))
