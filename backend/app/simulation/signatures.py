"""Drivers' signatures, for autographed trading cards (NMBeta 0.0.20.5).

A driver's handwriting and marker come from his name, so he signs the same
way for life. Drivers from a country with its own alphabet sign in it: the
tables below spell the names in engine.NATIONALITY_NAMES that way (a name
that isn't in them is signed in the usual alphabet). The fonts are cut down
to these letters; add a name and they need cutting again (the letters each
one has are in FONT_LETTERS, made by the same script).
"""

import random

from . import engine
from .signature_fonts import FONT_LETTERS

INKS = ("black", "black", "blue")
LATIN = ("mr-dafoe", "homemade-apple", "yellowtail", "meddon", "la-belle-aurore", "cedarville-cursive", "alex-brush", "great-vibes",
         "sacramento", "herr-von-muellerhoff", "mrs-saint-delafield", "nothing-you-could-do", "kristi", "pinyon-script", "zeyada", "qwigley")
SCRIPT_FONTS = {
    "greek": ("mynerve", "mansalva"),
    "cyrillic": ("marck-script", "bad-script"),
    "arabic": ("aref-ruqaa",),
    "hebrew": ("gveret-levin",),
    "devanagari": ("kalam", "amita"),
    "thai": ("charmonman", "srisakdi"),
    "chinese": ("zhi-mang-xing", "ma-shan-zheng", "liu-jian-mao-cao"),
    "japanese": ("yuji-boku", "zen-kurenaido"),
    "korean": ("nanum-pen-script", "nanum-brush-script"),
}


def _t(text):
    """"Ivan=Иван Al_Thani=آل_ثاني" as a dict (_ is a space)."""
    return {a.replace("_", " "): b.replace("_", " ") for a, b in (pair.split("=") for pair in text.split())}


GREEK_FIRST = _t("""Georgios=Γεώργιος Ioannis=Ιωάννης Konstantinos=Κωνσταντίνος Dimitrios=Δημήτριος Nikolaos=Νικόλαος Panagiotis=Παναγιώτης
Vasileios=Βασίλειος Christos=Χρήστος Athanasios=Αθανάσιος Michail=Μιχαήλ Evangelos=Ευάγγελος Spyridon=Σπυρίδων Antonios=Αντώνιος
Emmanouil=Εμμανουήλ Stavros=Σταύρος Alexandros=Αλέξανδρος Petros=Πέτρος Theodoros=Θεόδωρος Stefanos=Στέφανος Andreas=Ανδρέας
Kyriakos=Κυριάκος Angelos=Άγγελος Thanos=Θάνος Giannis=Γιάννης Nikos=Νίκος Kostas=Κώστας Dimitris=Δημήτρης Lefteris=Λευτέρης
Manolis=Μανώλης Stelios=Στέλιος Takis=Τάκης Yannis=Γιάννης Maria=Μαρία Eleni=Ελένη Aikaterini=Αικατερίνη Vasiliki=Βασιλική
Sofia=Σοφία Georgia=Γεωργία Dimitra=Δήμητρα Anastasia=Αναστασία Konstantina=Κωνσταντίνα Christina=Χριστίνα Ioanna=Ιωάννα
Paraskevi=Παρασκευή Despoina=Δέσποινα Athina=Αθηνά Eirini=Ειρήνη Angeliki=Αγγελική Theodora=Θεοδώρα Zoi=Ζωή""")
GREEK_LAST = _t("""Papadopoulos=Παπαδόπουλος Papadakis=Παπαδάκης Pappas=Παππάς Georgiou=Γεωργίου Nikolaidis=Νικολαΐδης Oikonomou=Οικονόμου
Papageorgiou=Παπαγεωργίου Vlachos=Βλάχος Karagiannis=Καραγιάννης Dimitriou=Δημητρίου Konstantinidis=Κωνσταντινίδης Antoniou=Αντωνίου
Christodoulou=Χριστοδούλου Ioannou=Ιωάννου Makris=Μακρής Alexiou=Αλεξίου Athanasiou=Αθανασίου Vasileiou=Βασιλείου Michailidis=Μιχαηλίδης
Theodorou=Θεοδώρου Karalis=Καραλής Kyriakou=Κυριάκου Angelopoulos=Αγγελόπουλος Stavropoulos=Σταυρόπουλος Panagiotopoulos=Παναγιωτόπουλος
Petropoulos=Πετρόπουλος Kontos=Κοντός Lambrou=Λάμπρου Mavros=Μαύρος Galanis=Γαλάνης Sotiriou=Σωτηρίου Raptis=Ράπτης Spanos=Σπανός
Zervas=Ζέρβας Tsakalos=Τσάκαλος Economou=Οικονόμου Katsaros=Κατσαρός Drakos=Δράκος Kostopoulos=Κωστόπουλος Manolas=Μανωλάς Psaltis=Ψάλτης
Samaras=Σαμαράς Triantafyllou=Τριανταφύλλου Vrettos=Βρεττός Xenakis=Ξενάκης Zografos=Ζωγράφος Papadopoulou=Παπαδοπούλου
Papadaki=Παπαδάκη Pappa=Παππά Nikolaidou=Νικολαΐδου Vlachou=Βλάχου Karagianni=Καραγιάννη Konstantinidou=Κωνσταντινίδου Makri=Μακρή
Michailidou=Μιχαηλίδου Angelopoulou=Αγγελοπούλου Stavropoulou=Σταυροπούλου Petropoulou=Πετροπούλου Mavrou=Μαύρου Galani=Γαλάνη
Spanou=Σπανού Zerva=Ζέρβα""")

RUSSIAN_FIRST = _t("""Alexander=Александр Dmitry=Дмитрий Sergey=Сергей Andrey=Андрей Alexey=Алексей Maxim=Максим Ivan=Иван Mikhail=Михаил
Nikita=Никита Artem=Артём Daniil=Даниил Kirill=Кирилл Egor=Егор Ilya=Илья Roman=Роман Pavel=Павел Vladimir=Владимир Nikolai=Николай
Denis=Денис Anton=Антон Yuri=Юрий Oleg=Олег Konstantin=Константин Vitaly=Виталий Timur=Тимур Ruslan=Руслан Stanislav=Станислав
Vadim=Вадим Matvey=Матвей Arseny=Арсений Gleb=Глеб Bogdan=Богдан Fyodor=Фёдор Grigory=Григорий Leonid=Леонид Viktor=Виктор
Anastasia=Анастасия Maria=Мария Daria=Дарья Anna=Анна Elena=Елена Olga=Ольга Natalia=Наталья Ekaterina=Екатерина Sofia=София
Polina=Полина Alina=Алина Ksenia=Ксения Victoria=Виктория Irina=Ирина Yulia=Юлия Svetlana=Светлана Tatiana=Татьяна Valeria=Валерия
Veronika=Вероника Alisa=Алиса""")
RUSSIAN_LAST = _t("""Ivanov=Иванов Smirnov=Смирнов Kuznetsov=Кузнецов Popov=Попов Vasiliev=Васильев Petrov=Петров Sokolov=Соколов
Mikhailov=Михайлов Novikov=Новиков Fedorov=Фёдоров Morozov=Морозов Volkov=Волков Alekseev=Алексеев Lebedev=Лебедев Semenov=Семёнов
Egorov=Егоров Pavlov=Павлов Kozlov=Козлов Stepanov=Степанов Nikolaev=Николаев Orlov=Орлов Andreev=Андреев Makarov=Макаров
Nikitin=Никитин Zakharov=Захаров Zaitsev=Зайцев Solovyov=Соловьёв Borisov=Борисов Yakovlev=Яковлев Grigoriev=Григорьев
Romanov=Романов Vorobyov=Воробьёв Sergeev=Сергеев Frolov=Фролов Belov=Белов Gusev=Гусев Titov=Титов Kiselev=Киселёв Tarasov=Тарасов
Medvedev=Медведев Sorokin=Сорокин Kovalev=Ковалёв Ilyin=Ильин Gerasimov=Герасимов Markov=Марков Komarov=Комаров Polyakov=Поляков
Shcherbakov=Щербаков Bogdanov=Богданов Vinogradov=Виноградов Davydov=Давыдов Karpov=Карпов Chernov=Чернов Gromov=Громов
Belyakov=Беляков""")
RUSSIAN_LAST.update({a + "a": b + "а" for a, b in list(RUSSIAN_LAST.items())})
RUSSIAN_LAST.update({"Kozlovsky": "Козловский", "Kozlovskaya": "Козловская"})

UKRAINIAN_FIRST = _t("""Oleksandr=Олександр Andriy=Андрій Dmytro=Дмитро Serhiy=Сергій Mykola=Микола Maksym=Максим Artem=Артем
Bohdan=Богдан Yaroslav=Ярослав Taras=Тарас Volodymyr=Володимир Ivan=Іван Denys=Денис Vitaliy=Віталій Roman=Роман Yuriy=Юрій Oleh=Олег
Pavlo=Павло Vladyslav=Владислав Danylo=Данило Kyrylo=Кирило Nazar=Назар Ihor=Ігор Ostap=Остап Rostyslav=Ростислав Vasyl=Василь
Anastasia=Анастасія Olena=Олена Iryna=Ірина Kateryna=Катерина Yulia=Юлія Oksana=Оксана Sofia=Софія Daryna=Дарина Viktoria=Вікторія
Solomiya=Соломія Khrystyna=Христина Marta=Марта Natalia=Наталія""")
UKRAINIAN_LAST = _t("""Shevchenko=Шевченко Kovalenko=Коваленко Bondarenko=Бондаренко Tkachenko=Ткаченко Kravchenko=Кравченко Boyko=Бойко
Melnyk=Мельник Kovalchuk=Ковальчук Oliynyk=Олійник Shevchuk=Шевчук Polishchuk=Поліщук Lysenko=Лисенко Moroz=Мороз Marchenko=Марченко
Savchenko=Савченко Rudenko=Руденко Petrenko=Петренко Klymenko=Клименко Pavlenko=Павленко Ponomarenko=Пономаренко Kuzmenko=Кузьменко
Levchenko=Левченко Hrytsenko=Гриценко Tkachuk=Ткачук Romanyuk=Романюк Kravets=Кравець Koval=Коваль Savchuk=Савчук Vasylenko=Василенко
Ivanov=Іванов Kovalevsky=Ковалевський Zhuravsky=Журавський Yaremchuk=Яремчук Didenko=Діденко Bilous=Білоус Honcharenko=Гончаренко
Fedorov=Федоров Ivanova=Іванова Kovalevska=Ковалевська Zhuravska=Журавська Fedorova=Федорова""")

HEBREW_FIRST = _t("""Alon=אלון Yonatan=יונתן Itai=איתי Omer=עומר Noam=נועם Eitan=איתן Ariel=אריאל Daniel=דניאל Guy=גיא Tomer=תומר
Yuval=יובל Nadav=נדב Amit=עמית Roee=רועי Ido=עידו Ofek=אופק Lior=ליאור Matan=מתן Shai=שי Uri=אורי Gal=גל Yoav=יואב Avi=אבי Erez=ארז
Asaf=אסף Dor=דור Elad=אלעד Barak=ברק Oren=אורן Ron=רון Noa=נועה Shira=שירה Maya=מאיה Tamar=תמר Yael=יעל Michal=מיכל Talia=טליה
Hila=הילה Dana=דנה Roni=רוני Adi=עדי Liat=ליאת Orly=אורלי Noya=נויה Inbar=ענבר""")
HEBREW_LAST = _t("""Cohen=כהן Levi=לוי Mizrahi=מזרחי Peretz=פרץ Biton=ביטון Dahan=דהן Avraham=אברהם Friedman=פרידמן Azoulay=אזולאי
Malka=מלכה Katz=כץ Yosef=יוסף David=דוד Amar=עמר Ohayon=אוחיון Hadad=חדד Gabay=גבאי Ben-David=בן-דוד Shapiro=שפירא Golan=גולן Day=דאי
Ashkenazi=אשכנזי Shalom=שלום Klein=קליין Barak=ברק Segal=סגל Rosenberg=רוזנברג Weiss=וייס Harari=הררי Navon=נבון Tal=טל Ben-Ami=בן-עמי
Carmeli=כרמלי Elbaz=אלבז Sasson=ששון Ziv=זיו Nir=ניר Shamir=שמיר Erez=ארז Gur=גור""")

ARABIC_FIRST = _t("""Mohammed=محمد Mohamed=محمد Ahmed=أحمد Khalid=خالد Khaled=خالد Rashid=راشد Rashed=راشد Rachid=رشيد Saeed=سعيد
Hamdan=حمدان Sultan=سلطان Abdulla=عبدالله Abdullah=عبدالله Saif=سيف Omar=عمر Majid=ماجد Majed=ماجد Hamad=حمد Faisal=فيصل Ali=علي
Khalifa=خليفة Mansoor=منصور Mansour=منصور Zayed=زايد Obaid=عبيد Humaid=حميد Juma=جمعة Yousef=يوسف Yusuf=يوسف Youssef=يوسف Hazza=هزاع
Nasser=ناصر Salem=سالم Thani=ثاني Ebrahim=إبراهيم Ibrahim=إبراهيم Hassan=حسن Marwan=مروان Mubarak=مبارك Fatima=فاطمة Fatma=فاطمة
Mariam=مريم Maryam=مريم Meryem=مريم Aisha=عائشة Shamma=شما Noura=نورة Hessa=حصة Maitha=ميثاء Latifa=لطيفة Amna=آمنة Alia=علياء
Mozah=موزة Moza=موزا Reem=ريم Sara=سارة Hind=هند Shaikha=شيخة Sheikha=شيخة Abdulaziz=عبدالعزيز Saud=سعود Fahad=فهد Turki=تركي
Nawaf=نواف Bandar=بندر Saleh=صالح Yazeed=يزيد Rakan=راكان Naif=نايف Mishal=مشعل Talal=طلال Waleed=وليد Walid=وليد Ziyad=زياد Ziad=زياد
Lama=لمى Haya=هيا Dana=دانة Jawaher=جواهر Lulwa=لولوة Lolwa=لولوة Amal=أمل Ghadah=غادة Abeer=عبير Rahaf=رهف Tamim=تميم Jassim=جاسم
Saad=سعد Ghanim=غانم Salman=سلمان Al_Mayassa=المياسة Noor=نور Nour=نور Aljazi=الجازي Hussain=حسين Isa=عيسى Rashid=راشد Jaffar=جعفر
Sayed=سيد Mahmood=محمود Mahmoud=محمود Fawaz=فواز Sami=سامي Qassim=قاسم Zainab=زينب Hala=هالة Amina=أمينة Batool=بتول Mostafa=مصطفى
Karim=كريم Kareem=كريم Amr=عمرو Tarek=طارق Sherif=شريف Hesham=هشام Hicham=هشام Ramy=رامي Islam=إسلام Adham=أدهم Hazem=حازم
Seif=سيف Yassin=ياسين Yassine=ياسين Fady=فادي Salma=سلمى Yasmin=ياسمين Yasmine=ياسمين Habiba=حبيبة Aya=آية Rana=رنا Dina=دينا Mai=مي
Malak=ملك Farida=فريدة Amine=أمين Mehdi=المهدي Hamza=حمزة Anas=أنس Ayoub=أيوب Ilyas=إلياس Adam=آدم Achraf=أشرف Hakim=حكيم Nabil=نبيل
Soufiane=سفيان Zakaria=زكرياء Othmane=عثمان Badr=بدر Reda=رضا Fatima_Zahra=فاطمة_الزهراء Khadija=خديجة Imane=إيمان Hajar=هاجر
Nadia=نادية Laila=ليلى Ghita=غيثة Hiba=هبة""")
ARABIC_LAST = _t("""Al_Dhaheri=الظاهري Al_Mazrouei=المزروعي Al_Shamsi=الشامسي Al_Ketbi=الكتبي Al_Suwaidi=السويدي Al_Mansoori=المنصوري
Al_Nuaimi=النعيمي Al_Naimi=النعيمي Al_Noaimi=النعيمي Al_Hammadi=الحمادي Al_Falasi=الفلاسي Al_Qubaisi=القبيسي Al_Marri=المري
Al_Romaithi=الرميثي Al_Rumaithi=الرميثي Al_Kaabi=الكعبي Al_Ameri=العامري Al_Mehairi=المهيري Al_Mheiri=المهيري Al_Muhairi=المهيري
Al_Zaabi=الزعابي Al_Blooshi=البلوشي Al_Hosani=الحوسني Al_Shehhi=الشحي Al_Neyadi=النيادي Al_Hashemi=الهاشمي Al_Hashimi=الهاشمي
Al_Tayer=الطاير Al_Mulla=الملا Al_Habtoor=الحبتور Al_Ghurair=الغرير Lootah=لوتاه Belhoul=بالهول Bin_Sulayem=بن_سليم Al_Mutawa=المطوع
Al_Jaziri=الجزيري Al_Otaibi=العتيبي Al_Qahtani=القحطاني Al_Ghamdi=الغامدي Al_Zahrani=الزهراني Al_Harbi=الحربي Al_Shahrani=الشهراني
Al_Dossari=الدوسري Al_Dosari=الدوسري Al_Doseri=الدوسري Al_Mutairi=المطيري Al_Anazi=العنزي Al_Shammari=الشمري Al_Juhani=الجهني
Al_Malki=المالكي Al_Subaie=السبيعي Al_Rashid=الراشد Al_Faisal=الفيصل Al_Saud=آل_سعود Al_Thunayan=الثنيان Al_Sheikh=آل_الشيخ Al_Amri=العمري
Al_Asmari=الأسمري Al_Omari=العمري Al_Hazmi=الحازمي Al_Shehri=الشهري Al_Sulaiman=السليمان Al_Muqrin=المقرن Bin_Laden=بن_لادن
Al_Jumaih=الجميح Al_Rajhi=الراجحي Al_Turki=التركي Al_Khaldi=الخالدي Al_Attiyah=العطية Al_Thani=آل_ثاني Al_Kuwari=الكواري
Al_Mannai=المناعي Al_Khater=الخاطر Al_Sulaiti=السليطي Al_Obaidli=العبيدلي Al_Hajri=الهاجري Al_Muhannadi=المهندي Al_Mohannadi=المهندي
Al_Emadi=العمادي Al_Ansari=الأنصاري Al_Sada=السادة Al_Jaber=الجابر Al_Khulaifi=الخليفي Al_Mahmoud=المحمود Al_Mahmood=المحمود
Al_Baker=الباكر Al_Hitmi=الهتمي Al_Fardan=الفردان Al_Khalifa=آل_خليفة Al_Sayed=السيد Al_Zayani=الزياني Al_Moayyed=المؤيد Kanoo=كانو
Fakhro=فخرو Al_Jishi=الجشي Al_Arrayed=العريض Al_Rumaihi=الرميحي Al_Alawi=العلوي Al_Qassab=القصاب Al_Musallam=المسلم
Al_Shirawi=الشيراوي Al_Bassam=البسام Al_Ghanem=الغانم Al_Saad=السعد Janahi=جناحي Hassan=حسن Ibrahim=إبراهيم Mohamed=محمد Ali=علي
Mahmoud=محمود Mostafa=مصطفى El_Sayed=السيد Abdel_Rahman=عبد_الرحمن Salah=صلاح Farouk=فاروق Fathy=فتحي Gamal=جمال Hamdy=حمدي Kamal=كمال
Mansour=منصور Nasser=ناصر Osman=عثمان Ramadan=رمضان Saad=سعد Sharaf=شرف Soliman=سليمان Zaki=زكي El_Masry=المصري Hegazy=حجازي
Shawky=شوقي Abdelaziz=عبدالعزيز Fouad=فؤاد Helmy=حلمي Lotfy=لطفي Naguib=نجيب Rizk=رزق Tawfik=توفيق Wahba=وهبة El_Amrani=العمراني
Benali=بنعلي Alaoui=العلوي Bennani=بناني El_Idrissi=الإدريسي Tazi=التازي Berrada=برادة Fassi=الفاسي Chraibi=الشرايبي El_Fassi=الفاسي
Lahlou=لحلو Benjelloun=بنجلون Sekkat=السقاط Kettani=الكتاني El_Mansouri=المنصوري Ouazzani=الوزاني Hakimi=حكيمي Ziyech=زياش
Amrabat=أمرابط Boufal=بوفال En-Nesyri=النصيري Saiss=سايس Bounou=بونو Ait=آيت Bouzid=بوزيد Cherkaoui=الشرقاوي Bakkali=البقالي
Naciri=الناصري Raji=راجي Slaoui=السلاوي Zniber=زنيبر Belhaj=بلحاج""")

HINDI_FIRST = _t("""Arjun=अर्जुन Rohan=रोहन Aditya=आदित्य Vikram=विक्रम Rahul=राहुल Karan=करण Siddharth=सिद्धार्थ Aarav=आरव Vivaan=विवान
Ishaan=ईशान Kabir=कबीर Aryan=आर्यन Nikhil=निखिल Pranav=प्रणव Rajesh=राजेश Sanjay=संजय Amit=अमित Varun=वरुण Kunal=कुणाल Harsh=हर्ष
Akshay=अक्षय Dev=देव Jehan=जेहान Kush=कुश Naren=नरेन Narain=नारायण Karthik=कार्तिक Ashwin=अश्विन Manav=मानव Shreyas=श्रेयस Yash=यश
Tanay=तनय Arnav=अर्णव Rishi=ऋषि Gaurav=गौरव Abhishek=अभिषेक Vihaan=विहान Aniket=अनिकेत Raghav=राघव Sahil=साहिल Priya=प्रिया
Ananya=अनन्या Aditi=अदिति Diya=दीया Isha=ईशा Kavya=काव्या Meera=मीरा Neha=नेहा Pooja=पूजा Riya=रिया Saanvi=सान्वी Sneha=स्नेहा Tara=तारा
Aisha=आयशा Anjali=अंजलि Divya=दिव्या Lakshmi=लक्ष्मी Nandini=नंदिनी Shruti=श्रुति Zara=ज़ारा""")
HINDI_LAST = _t("""Sharma=शर्मा Verma=वर्मा Patel=पटेल Gupta=गुप्ता Singh=सिंह Kumar=कुमार Reddy=रेड्डी Iyer=अय्यर Nair=नायर Menon=मेनन
Rao=राव Shah=शाह Mehta=मेहता Joshi=जोशी Desai=देसाई Kapoor=कपूर Malhotra=मल्होत्रा Chopra=चोपड़ा Bhatia=भाटिया Banerjee=बनर्जी
Chatterjee=चटर्जी Mukherjee=मुखर्जी Das=दास Bose=बोस Pillai=पिल्लै Krishnan=कृष्णन Subramanian=सुब्रमण्यन Agarwal=अग्रवाल Jain=जैन
Saxena=सक्सेना Mishra=मिश्रा Pandey=पांडे Tiwari=तिवारी Chauhan=चौहान Thakur=ठाकुर Sinha=सिन्हा Kulkarni=कुलकर्णी Deshpande=देशपांडे
Naidu=नायडू Shetty=शेट्टी Hegde=हेगड़े Kamath=कामत Bhat=भट Gill=गिल Sandhu=संधू Dhillon=ढिल्लों Grewal=ग्रेवाल Sethi=सेठी Arora=अरोड़ा
Khanna=खन्ना Ahuja=आहूजा Chandhok=चंडोक Karthikeyan=कार्तिकेयन Raman=रमन Venkatesh=वेंकटेश Ganguly=गांगुली Dutta=दत्ता Ghosh=घोष
Sen=सेन Varma=वर्मा""")

THAI_FIRST = _t("""Tanart=ธนาตย์ Somchai=สมชาย Nattapong=ณัฐพงษ์ Kittisak=กิตติศักดิ์ Chaiwat=ชัยวัฒน์ Anucha=อนุชา Pongsakorn=พงศกร
Thanapat=ธนภัทร Teerapat=ธีรภัทร Sarawut=สราวุธ Kritsada=กฤษดา Wichai=วิชัย Nattawut=ณัฐวุฒิ Phanuwat=ภานุวัฒน์ Arthit=อาทิตย์
Suphachai=ศุภชัย Tanapon=ธนพล Pakin=ภาคิน Sasakorn=ศศกร Kantadhee=กันตธีร์ Tin=ติณณ์ Kiattisak=เกียรติศักดิ์ Phiraphong=พีรพงศ์
Nuttapol=ณัฐพล Chanon=ชานนท์ Panthep=พันธ์เทพ Ratchanon=รัชชานนท์ Thanakrit=ธนกฤต Weerapat=วีรภัทร Siwakorn=ศิวกร Siriporn=ศิริพร
Ploy=พลอย Nattaya=ณัฐญา Kanokwan=กนกวรรณ Pimchanok=พิมพ์ชนก Supaporn=สุภาพร Arunee=อรุณี Chompoo=ชมพู่ Mali=มะลิ Pornthip=พรทิพย์
Ratchanee=รัชนี Sukanya=สุกัญญา Waraporn=วราภรณ์ Kamonchanok=กมลชนก Pailin=ไพลิน""")
THAI_LAST = _t("""Sathienthirakul=เสถียรธีระกุล Srirachakorn=ศรีราชากร Chaiyaporn=ไชยพร Thongchai=ธงชัย Saetang=แซ่ตั้ง Rattanakul=รัตนกุล
Wongsawat=วงศ์สวัสดิ์ Siriwat=ศิริวัฒน์ Kittikorn=กิตติกร Boonmee=บุญมี Sukprasert=สุขประเสริฐ Thammasat=ธรรมศาสตร์ Chantharat=จันทรัตน์
Phanthong=พันธ์ทอง Charoenkul=เจริญกุล Jaroensuk=เจริญสุข Somsri=สมศรี Kaewkla=แก้วกล้า Prasertsak=ประเสริฐศักดิ์ Wattanakul=วัฒนกุล
Sombat=สมบัติ Chaisiri=ชัยศิริ Intarachai=อินทรชัย Ruangsri=เรืองศรี Sangthong=แสงทอง Pattanapong=พัฒนพงษ์ Panyarachun=ปันยารชุน
Sukjai=สุขใจ Wanichkul=วาณิชย์กุล Thanomsak=ถนอมศักดิ์ Kongsuk=คงสุข Phromma=พรหมมา Yodmanee=ยอดมณี Limsakul=ลิ้มสกุล
Suwannarat=สุวรรณรัตน์ Chokchai=โชคชัย Nakprasert=นาคประเสริฐ Wongchai=วงศ์ชัย""")

CHINESE_FIRST = _t("""Wei=伟 Hao=浩 Jun=军 Lei=磊 Yang=洋 Jie=杰 Tao=涛 Peng=鹏 Bo=波 Chen=晨 Hui=辉 Ming=明 Qiang=强 Gang=刚 Long=龙 Feng=峰
Kai=凯 Yu=宇 Zhen=震 Rui=睿 Haoran=浩然 Yuxuan=宇轩 Zihao=子豪 Junjie=俊杰 Guanyu=冠宇 Zhiwei=志伟 Jiahao=嘉豪 Tianyu=天宇 Yifan=一凡
Haoyu=浩宇 Mingyu=明宇 Ruixuan=睿轩 Bowen=博文 Xiang=翔 Lin=林 Shuai=帅 Cheng=成 Yong=勇 Jian=健 Dong=东 Li=丽 Mei=梅 Xin=欣 Yan=燕
Ying=颖 Jing=静 Lan=兰 Hua=华 Fang=芳 Na=娜 Xiaomei=晓梅 Yuxi=雨曦 Zihan=子涵 Yutong=雨桐 Shiyu=诗雨 Ruoxi=若曦 Xinyi=欣怡 Jiayi=佳怡
Yiting=怡婷 Siqi=思琪""")
CHINESE_LAST = _t("""Wang=王 Li=李 Zhang=张 Liu=刘 Chen=陈 Yang=杨 Huang=黄 Zhao=赵 Wu=吴 Zhou=周 Xu=徐 Sun=孙 Ma=马 Zhu=朱 Hu=胡 Guo=郭
He=何 Lin=林 Luo=罗 Gao=高 Zheng=郑 Liang=梁 Xie=谢 Song=宋 Tang=唐 Han=韩 Feng=冯 Deng=邓 Cao=曹 Peng=彭 Zeng=曾 Xiao=肖 Tian=田
Dong=董 Pan=潘 Yuan=袁 Cai=蔡 Jiang=蒋 Yu=余 Du=杜 Ye=叶 Cheng=程 Wei=魏 Su=苏 Lu=卢 Ding=丁 Ren=任 Shen=沈 Yao=姚 Jin=金 Fu=傅
Zhong=钟 Cui=崔 Tan=谭 Liao=廖 Fan=范 Wen=文 Shi=石 Qin=秦 Kong=孔""")
TAIWAN_FIRST = _t("""Wei-Lun=偉倫 Chia-Hao=家豪 Chih-Wei=志偉 Yu-Ting=宇廷 Po-Han=柏翰 Cheng-Yu=承佑 Tsung-Han=宗翰 Kuan-Ting=冠廷
Yi-Hsuan=奕軒 Shih-Chieh=世杰 Chun-Hung=俊宏 Hsin-Yu=信宇 Jui-Lin=瑞麟 Ming-Che=明哲 Tzu-Hao=子豪 Yen-Chun=彥君 Ting-Wei=廷威 Hao-Yu=浩宇
Pin-Jui=品叡 Bo-Wen=博文 Yu-Chen=雨晨 Hsin-Yi=欣怡 Shu-Fen=淑芬 Ya-Ting=雅婷 Pei-Shan=佩珊 Chia-Ying=佳穎 Yi-Ling=怡伶 Hui-Ju=惠如
Wen-Ting=文婷 Mei-Ling=美玲 Tzu-Yu=子瑜 Pin-Yu=品妤 Chien-Ju=倩如""")
TAIWAN_LAST = _t("""Chen=陳 Lin=林 Huang=黃 Chang=張 Lee=李 Wang=王 Wu=吳 Liu=劉 Tsai=蔡 Yang=楊 Hsu=許 Cheng=鄭 Hsieh=謝 Kuo=郭 Hung=洪
Tseng=曾 Chiu=邱 Liao=廖 Lai=賴 Chou=周 Yeh=葉 Su=蘇 Chuang=莊 Lu=呂 Chiang=江 Ho=何 Lo=羅 Kao=高 Chu=朱 Pan=潘 Chien=簡 Fang=方""")

JAPANESE_FIRST = _t("""Haruto=陽翔 Sota=蒼太 Yuto=悠斗 Riku=陸 Ren=蓮 Hinata=陽向 Minato=湊 Takumi=匠 Kaito=海斗 Yuki=祐希 Daiki=大輝 Kenta=健太
Shota=翔太 Ryota=亮太 Naoki=直樹 Takuya=拓也 Kazuki=和輝 Yusuke=祐介 Kohei=航平 Hiroki=大樹 Tatsuya=達也 Masato=正人 Kenji=健二 Satoshi=聡
Takeshi=武 Hiroshi=浩 Koji=浩二 Kei=圭 Tomoki=智樹 Yuya=裕也 Sho=翔 Ryo=涼 Daisuke=大輔 Akira=明 Makoto=誠 Shinji=真司 Taiga=大河
Sora=空 Itsuki=樹 Yamato=大和 Asahi=朝陽 Ryusei=流星 Kotaro=光太郎 Shun=俊 Jun=純 Hayato=隼人 Kosuke=康介 Keisuke=圭佑 Tsubasa=翼
Yuma=悠真 Yui=結衣 Hina=陽菜 Sakura=さくら Aoi=葵 Mei=芽依 Rin=凛 Yuna=結菜 Akari=明里 Koharu=小春 Haruka=遥 Misaki=美咲 Nanami=七海
Ayaka=彩花 Miku=未来 Saki=咲希 Kaho=果歩 Riko=莉子 Mio=美桜 Natsuki=夏希 Emi=恵美""")
JAPANESE_LAST = _t("""Sato=佐藤 Suzuki=鈴木 Takahashi=高橋 Tanaka=田中 Watanabe=渡辺 Ito=伊藤 Yamamoto=山本 Nakamura=中村 Kobayashi=小林
Kato=加藤 Yoshida=吉田 Yamada=山田 Sasaki=佐々木 Yamaguchi=山口 Matsumoto=松本 Inoue=井上 Kimura=木村 Hayashi=林 Shimizu=清水
Yamazaki=山崎 Mori=森 Abe=阿部 Ikeda=池田 Hashimoto=橋本 Yamashita=山下 Ishikawa=石川 Nakajima=中島 Maeda=前田 Fujita=藤田 Ogawa=小川
Goto=後藤 Okada=岡田 Hasegawa=長谷川 Murakami=村上 Kondo=近藤 Ishii=石井 Saito=斎藤 Sakamoto=坂本 Endo=遠藤 Aoki=青木 Fujii=藤井
Nishimura=西村 Fukuda=福田 Ota=太田 Miura=三浦 Fujiwara=藤原 Okamoto=岡本 Matsuda=松田 Nakagawa=中川 Nakano=中野 Harada=原田 Ono=小野
Tamura=田村 Takeuchi=竹内 Kaneko=金子 Wada=和田 Nakayama=中山 Ishida=石田 Ueda=上田 Morita=森田 Hara=原 Shibata=柴田 Sakai=酒井
Kudo=工藤 Yokoyama=横山 Miyazaki=宮崎 Miyamoto=宮本 Uchida=内田 Takagi=高木 Ando=安藤 Taniguchi=谷口 Maruyama=丸山 Imai=今井 Takada=高田
Fujimoto=藤本 Takeda=武田 Murata=村田 Ueno=上野 Sugiyama=杉山 Masuda=増田 Hirano=平野 Otsuka=大塚 Chiba=千葉 Kubo=久保 Matsui=松井
Iwasaki=岩崎 Sakurai=桜井 Kinoshita=木下 Noguchi=野口 Matsuo=松尾 Nomura=野村 Kikuchi=菊地 Sano=佐野 Onishi=大西 Sugimoto=杉本 Arai=新井""")

KOREAN_FIRST = _t("""Min-jun=민준 Seo-jun=서준 Do-yun=도윤 Ha-joon=하준 Ji-ho=지호 Joon-young=준영 Hyun-woo=현우 Ji-hoon=지훈 Sung-min=성민
Dong-hyun=동현 Jae-won=재원 Tae-yang=태양 Woo-jin=우진 Seung-hyun=승현 Jin-woo=진우 Young-ho=영호 Sang-woo=상우 Kyung-soo=경수
Jung-ho=정호 Yoon-seok=윤석 Hyun-jun=현준 Si-woo=시우 Eun-woo=은우 Gun-woo=건우 Jae-hyun=재현 Min-ho=민호 Tae-hoon=태훈 Jun-seo=준서
Ye-jun=예준 Kang-min=강민 Seo-yeon=서연 Ji-woo=지우 Ha-eun=하은 Min-seo=민서 Seo-yun=서윤 Ji-min=지민 Soo-ah=수아 Yu-na=유나 Da-eun=다은
Eun-ji=은지 Hye-jin=혜진 So-yeon=소연 Ye-eun=예은 Chae-won=채원 Ji-yeon=지연 Na-yeon=나연 Hae-won=해원 Su-bin=수빈""")
KOREAN_LAST = _t("""Kim=김 Lee=이 Park=박 Choi=최 Jung=정 Kang=강 Cho=조 Yoon=윤 Jang=장 Lim=임 Han=한 Oh=오 Seo=서 Shin=신 Kwon=권 Hwang=황
Ahn=안 Song=송 Jeon=전 Hong=홍 Yoo=유 Ko=고 Moon=문 Yang=양 Son=손 Bae=배 Baek=백 Heo=허 Nam=남 Noh=노 Ha=하 Kwak=곽 Sung=성 Cha=차
Joo=주 Woo=우 Min=민 Ryu=류 Na=나 Jin=진""")


def _serbian(name):
    """Serbian's two alphabets match letter for letter."""
    pairs = {"dž": "џ", "lj": "љ", "nj": "њ", "a": "а", "b": "б", "c": "ц", "č": "ч", "ć": "ћ", "d": "д", "đ": "ђ", "e": "е", "f": "ф", "g": "г",
             "h": "х", "i": "и", "j": "ј", "k": "к", "l": "л", "m": "м", "n": "н", "o": "о", "p": "п", "r": "р", "s": "с", "š": "ш", "t": "т",
             "u": "у", "v": "в", "z": "з", "ž": "ж"}
    out, i, low = "", 0, name.lower()
    while i < len(name):
        size = 2 if low[i:i + 2] in pairs else 1
        letter = pairs.get(low[i:i + size])
        if letter is None:
            return None
        out += letter.upper() if name[i].isupper() else letter
        i += size
    return out


SERBIAN = {n: _serbian(n) for group in engine.NATIONALITY_NAMES.get("Serbia", ()) for n in group}
# country: (script, first names, last names, last name first)
COUNTRIES = {"Greece": ("greek", GREEK_FIRST, GREEK_LAST, None), "Russia": ("cyrillic", RUSSIAN_FIRST, RUSSIAN_LAST, None),
             "Ukraine": ("cyrillic", UKRAINIAN_FIRST, UKRAINIAN_LAST, None), "Serbia": ("cyrillic", SERBIAN, SERBIAN, None),
             "Israel": ("hebrew", HEBREW_FIRST, HEBREW_LAST, None), "India": ("devanagari", HINDI_FIRST, HINDI_LAST, None),
             "Thailand": ("thai", THAI_FIRST, THAI_LAST, None), "China": ("chinese", CHINESE_FIRST, CHINESE_LAST, ""),
             "Taiwan": ("japanese", TAIWAN_FIRST, TAIWAN_LAST, ""), "Japan": ("japanese", JAPANESE_FIRST, JAPANESE_LAST, " "),
             "South Korea": ("korean", KOREAN_FIRST, KOREAN_LAST, "")}
COUNTRIES.update({c: ("arabic", ARABIC_FIRST, ARABIC_LAST, None) for c in ("UAE", "Saudi Arabia", "Qatar", "Bahrain", "Egypt", "Morocco")})
COUNTRIES["United Arab Emirates"] = COUNTRIES["UAE"]


def native_name(name, country):
    """(script, the name in his country's alphabet), or None."""
    if country not in COUNTRIES:
        return None
    script, firsts, lasts, family_first = COUNTRIES[country]
    words = str(name).split(" ")
    if words[-1] in ("Jr.", "Sr.", "II", "III", "IV"):
        words.pop()
    for i in range(1, len(words)):
        first, last = firsts.get(" ".join(words[:i])), lasts.get(" ".join(words[i:]))
        if first and last:
            return script, f"{first} {last}" if family_first is None else f"{last}{family_first}{first}"
    return None


def signature(name):
    """{"text", "font", "ink", "tilt"} for a driver, the same every time."""
    native = native_name(name, (engine.get_driver_home(name) or "").split(", ")[-1])
    script, text = native or (None, name)
    rng = random.Random(f"signature:{name}")
    fonts = SCRIPT_FONTS[script] if script else LATIN
    needs = set(text) - {" "}
    able = [f for f in fonts if needs <= FONT_LETTERS[f]]
    if not able:   # a letter none of them has
        text, able = name, [f for f in LATIN if set(name) - {" "} <= FONT_LETTERS[f]] or ["meddon"]
    return {"text": text, "font": rng.choice(able), "ink": rng.choice(INKS), "tilt": rng.randint(-6, -2)}
