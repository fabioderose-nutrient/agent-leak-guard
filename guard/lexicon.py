"""Words that help the detectors in running text, where no label announces a name or a health detail."""

import re

# Common first names of many origins, written for this project.
FIRST_NAMES = frozenset("""
aaron abdul abdullah abel abigail adam adama adel adele adrian adriana agata agnes agnieszka ahmad ahmed aicha aidan aiko aileen aisha aisling ajay akira alain alan alana
alastair albert alberto alejandra alejandro aleksandr aleksandra alena alessandra alessandro alessia alex alexander alexandra alexandre alexis alfie alfonso alfred ali alice alicia alina
alisha alison alistair allison alma alvaro amadou amalia amanda amara amelia amelie amina aminata amir amira amit amy ana anais anastasia anders andre andrea andreas andrei andrew andrzej andy
aneta angela angelina angelo angus anika anil anita anja anjali ankit ann anna annabel anne annette annie anouk anthony antoine anton antonia antonio anya aoife arash archie ariana arjun armando
arnaud arthur arturo arun asha ashley ashok asif asma astrid athena aurelie aurora ava axel ayesha aylin ayo ayumi aziz barbara bart bartosz beata beatrice beatriz becky belinda ben benedict
benjamin benoit bernadette bernard bernd bert beth bethany betty beverley bianca bilal birgit bjorn blanca bogdan boris brandon brenda brendan brian bridget brigitte britta bronwyn bruce bruno
bryan burak caitlin callum camila camille candice cara carina carl carla carlo carlos carmen carolina caroline carolyn carsten catalina caterina catherine cathy cecilia cecile cedric celeste celia
celine cem cesar chandra chantal charlie charles charlotte chen cheng cheryl chiara chidi chinedu chioma chloe chris christa christelle christina christine christoph christophe christopher
chukwudi ciara cillian claire clara clare claude claudia claudio clemens clement clementine colin colleen conor connor constance constantin cora corinne cristina curtis cynthia daan damien damian
dan dana daniel daniela daniele danielle danny daria dario darius darren dave david dawid debbie deborah declan deepa deepak deirdre delphine denis denise dennis derek dermot desmond devon diana
diane diego dieter dilip dimitri dina dinesh dirk divya dmitri dolores dominic dominik dominika dominique don donald donna doris dorota dorothy doug douglas duncan dylan eamon ebony ed eddie
edgar edith edmund eduardo edward edwin efua eileen eirik ekaterina elaine eleanor elena eleni eleonora elias elif elin elina elisa elisabeth elise eliza elizabeth ella ellen ellie elliot elliott
eloise elsa emeka emil emilia emilie emilio emily emma emmanuel emre enrico enrique eric erica erik erika erin ernest ernesto esra esteban estelle esther ethan etienne eugene eugenia eva evan
evelyn ewa ewan fabian fabien fabio fabrice farah farid fatima fatma fatou federica federico felicity felipe felix femi fergus fernanda fernando filip filippo finn fiona flavia florian
fran frances francesca francesco francine francis francisca francisco franck francois francoise frank franz fred freddie frederic frederick frederik freya friedrich gabriel gabriela
gabriele gabrielle gail gareth gary gavin gemma genevieve geoff geoffrey george georgia georgina gerald gerard gerardo gerd gerhard giacomo gianluca gillian gina giorgia giorgio giovanna giovanni
gisela giulia giulio giuseppe gloria gordon graham greg gregor gregory greta grzegorz guido guillaume guillermo gunther gustavo guy gwen habib hadiya hakim hamid hamish hamza han hana
hanna hannah hans harald haris harold harriet harry haruki haruto hasan hassan hector heidi heike heinrich helen helena helene helga helmut henri henrik henrietta henry herbert hilary hilda hiroshi
holger hugh hugo huda hussein ian ibrahim ida ifeoma ignacio igor ikram ilaria ilse iman imogen imran ines inga inge ingrid ioana ioannis irena irene irina isaac isabel isabella isabelle
isha ishaan isla ismail ivan ivana ivo jaap jabari jacek jackie jacob jacqueline jacques jade jakob jakub jamal james jamie jamila jan jana jane janet janice janine jaroslaw jasmin jasmine jason javier
jean jeanette jeanne jeff jeffrey jelena jenna jennifer jenny jens jeremy jerome jerry jesper jessica jesus jill jim jimena jimmy joan joana joanna joanne joao joaquin jochen jodie joe joel johan
johann johanna johannes john johnny jon jonas jonathan jorge jose josef josefa joseph josephine joshua joyce juan juanita judith judy julia julian juliana julie julien juliet juliette julio julius
jun jurgen justin justine justyna kaitlyn kamal kamila karen karim karin karina karl karla karolina kasia katarina katarzyna kate katerina katharina katherine kathleen kathrin kathryn kathy katie
katja katrin kay kayla kazuki keiko keith kelechi kelly ken kenji kenneth kerry kevin khadija khaled khalid kieran kim kimberly kiran kirsten kirsty klara klaus konrad konstantin kristen
kristian kristin kristina kristof krzysztof kumar kurt kwabena kwame kyle lachlan laila lakshmi lamar lamine lara lars latoya laszlo laura lauren laurence laurent lea leah leandro lee leila leo leon leona leonard
leonardo leonie leroy leslie leticia lewis li liam lidia liesbeth lila lilian liliana lillian lina linda lindsay lindsey ling linh lionel lisa livia liz lizzie lola lorena lorenzo loretta lorna
lorraine lothar lou louis louise luc luca lucas lucia luciana luciano lucie lucien lucinda lucy ludovic luigi luis luisa lukas luke luna lydia lynn maarten mabel maciej madeleine madison mads magali
magda magdalena magnus maha mahmoud mai maja makoto malcolm malgorzata malik mamadou mandy manfred manish manon manuel manuela mara marc marcel marcela marcello marcelo marcia marcin marco marcos
marcus marek margaret margarita margaux margot maria mariam mariana marianne marie marielle marija marika marilyn marina mario marion marisa marisol marius marjorie marlene marta martha martin martina
martine marvin mary maryam masako mateo mateusz mathias mathieu mathilde matilda matt matteo matthew matthias matthieu maureen maurice mauricio mauro maxime maximilian maya mbali megan mehdi mehmet
mei melanie melinda melissa mercedes meredith mia micah michael michaela michal michel michele micheline michelle miguel mika mikael mike mikhail mila milan milena milos mina ming mira miranda
mireille miriam mirjam mitchell miyuki modou mohamed mohammad mohammed moira molly monica monika monique morag morgan moritz moses mostafa muhammad muriel murray musa mustafa myriam nabil nadia nadine
nadege naima nana nancy naomi narges nasser natalia natalie natasha nathalie nathan nathaniel neha neil nelson nia niall nicholas nick nicki nicola nicolas nicole nigel nikhil nikita niklas nikola
nikolai nikolaus nils nina nisha nkechi noah noel noemi noor nora norbert norma norman nuno nuria nyla obinna octavia odette ola olaf oleg olena olga oliver olivia olivier olumide omar oona orla
oscar oskar otto owen pablo padraig pamela paola paolo parisa pascal pascale patrice patricia patricio patrick patrizia patryk patty paul paula pauline paulo pavel pawel pedro peggy penelope pernille perry
pete peter petra petros phil philip philippa philippe phillip phoebe pia pierre pieter pilar piotr pippa pooja prakash preeti priya priyanka przemyslaw rabia rachel radek radoslaw rafael
rafal raghav raheem rahul raj rajesh ralf ralph ramesh ramon rania raphael raquel rashid raul ravi raymond rebecca regina reiner reinhard rekha remi renata renate rene renee reza rhiannon rhys
ricardo riccardo richard rick ricky rita robert roberta roberto robin rocio rodrigo roger rohan roisin roland rolf romain roman ron ronald ronan rosa rosalie rosalind rosanna rosario rosemary rosie ross
roxane roxana roy ruben rubina rudolf rui rupert russell ruth ryan saanvi sabina sabine sabrina sadia said salim sally salma salman salvatore sam samantha samir samira samuel sana sandra sandrine sandro
sanjay sanjeev santiago sara sarah saskia satoshi scott sean sebastian sebastien selin selina selma serena serge sergei sergey sergio seth shabnam shane shanice shannon sharon shaun shauna shawn sheila
shelley shirley shreya shu sibusiso sidney siegfried sigrid silas silke silvia simon simona simone sinead siobhan sofia sofie sol solange sonia sonja soo sophia sophie soren stacey stan stanislaw stanley
stefan stefania stefanie steffen stella stephan stephane stephanie stephen steve steven stewart stuart sujata sunil sunita susan susanna susanne suzanne svetlana sven sylvain sylvia sylvie tabitha
tadeusz tamara tamsin tanisha tania tanja tanya tara tariq tatiana ted teresa terence terry tess thabo thandiwe thea theo theodora theodore theresa therese thibault thierry thomas thorsten tiago
tiffany tim timo timothy tina tobias toby todd tom tomas tomasz tommaso tommy toni tony torsten tracey tracy trevor tricia trish trudy tyler tyrone udo ulrich ulrike uma umar ursula uwe valentin
valentina valeria valerie vanessa vera veronica veronika veronique vicente vicky victor vijay vikram viktor viktoria vincent vincenzo viola virginia virginie vivek vivian viviane vladimir volker
walter wanda wei wendy wenjing werner wilhelm william willem wojciech wolfgang xavier xiao ximena yan yannick yara yasmin yasmine yasuko yan ying yolanda yosef yoshi youssef yuki yuri yusuf yvette yvonne
zachary zahra zainab zanele zara zbigniew zeynep zhang zoe zofia zuzanna ngozi folasade temitope oluwaseun ayodele chiamaka uchenna adaeze akosua abena kofi yaw nneka tunde bola
""".split())

# First names that are also ordinary words or places: they count only in front of a surname.
AMBIGUOUS = frozenset("""
rosemary jasmine jasmin harry ebony felicity sally nana mina mira cora sana ines asha viola will mark may grace rose hope faith joy april june victoria sydney florence paris chelsea jordan dallas austin bill pat art drew chase summer amber ruby violet lily daisy iris ivy olive dawn eve
carol crystal max rich rob sue penny charity christian dean miles grant ray angel page reed wade cliff dale glen heath gene josh jack bob nick guy frank don said jean jade sam ed pete li lee chen han
sol ross roman robin rick perry milan mercedes marina madison kay ken kelly jesus jan jun jerry georgia francis devon chris virginia aurora athena angus morgan nelson noel norman kim luna mai
lou lourdes lance pierce hunter carter mason taylor cooper parker harper brook brooke sage pearl opal ginger autumn melody harmony destiny trinity savannah charlotte ying yan soo shu wei ming mei
ola ali alma aria ava clement constance celeste stella viola regina roy stewart scott stanley walter shannon tyler troy lincoln washington jackson
""".split())

# Words that follow a first name in a place, a company or a title, and are not a surname.
NOT_SURNAMES = frozenset("""
street road avenue lane close drive way court crescent gardens terrace row mews place square grove hill boulevard station house park bridge tower hall hospital clinic school college university church
cathedral library museum hotel airport centre center building office kitchen cafe restaurant bar shop store market bank services service solutions systems group limited ltd llc inc gmbh plc company co
partners associates holdings foundation trust institute council agency department team street's day week month year period monday tuesday wednesday thursday friday saturday sunday january february march
april may june july august september october november december island islands lake river bay beach city county state north south east west english french german spanish line lines edition version release
project plan report update meeting conference award prize theatre theater stadium arena festival cup league suite room floor wing desk support studio labs technologies software insurance logistics
consulting bakery pharmacy surgery practice garage motors properties lettings airlines railway the and for from with please thanks regards re fwd
""".split())

# Conditions, treatments and medicines that name a health detail on their own.
_HEALTH = """
addison's|adhd|alcoholism|alzheimer(?:'s)?|an[a]?emi[ac]|angina|anorexi[ac]|arrhythmia|arthritis|asperger(?:'s)?|autis(?:m|tic)|bipolar|bulimi[ac]|(?:breast|lung|bowel|prostate|skin|ovarian) cancer|
cardiac arrest|cerebral palsy|chemo|cirrhosis|co?eliac(?: disease)?|colitis|copd|crohn(?:'s)?(?: disease)?|cystic fibrosis|deep vein thrombosis|depressive|dyslexi[ac]|eczema|endometriosis|
fibromyalgia|gestational diabetes|glaucoma|gout|h(?:a)?emophilia|heart (?:attack|failure|disease|surgery|bypass)|hernia|herniated disc|hypertension|high blood pressure|hyperthyroidism|hypothyroidism|
hysterectomy|ibs|infertility|ivf|kidney (?:stones?|failure|disease|transplant)|leuk(?:a)?emia|lupus|lymphoma|mastectomy|melanoma|migraines?|miscarriage|motor neurone disease|narcolepsy|
nervous breakdown|obsessive[- ]compulsive|ocd|osteoporosis|panic attacks?|parkinson(?:'s)?(?: disease)?|pneumonia|postnatal depression|psoriasis|psychosis|ptsd|radiotherapy|rheumatoid arthritis|
sciatica|sickle cell(?: disease| an[a]?emia)?|sleep apn(?:o)?ea|tuberculosis|tumou?r|ulcerative colitis|(?:mild |minor )?stroke(?! of)|burnout|anaphyla(?:xis|ctic)|
hernie discale|bandscheibenvorfall|slipped disc|(?:hip|knee) replacement|(?:alcohol|drug|opioid) (?:dependency|addiction|abuse)|rehab(?:ilitation)? programme|registered blind|(?:taking|on) lithium|t[12]dm|copd|hba1c|diabète|dépression|asthme|épilepsie|grossesse|enceinte|diabetes|depression(?:en)?|asthma|epilepsie|schwanger(?:schaft)?|krebs|bluthochdruck|embarazada|cáncer|depresión|epilepsia|
adderall|amitriptyline|ibuprofen|naloxone|lithium carbonate|levothyroxine|methadone|methotrexate|metformin|morphine|oxycodone|pregabalin|gabapentin|prozac|ritalin|salbutamol|ventolin|
tamoxifen|tramadol|valium|warfarin|xanax|zoloft|ozempic|semaglutide|epipen|antidepressants?|antiretrovirals?|beta[- ]blockers?|
[a-z]{3,12}(?:pril|sartan|statin|olol|cillin|mycin|azole|prazole|oxetine|traline|azepam|zolam|gliptin|gliflozin|tidine|triptan|parin|xaban|tinib|zumab|ximab|limumab|setron|citalopram|epine|idone|trigine|profen|setamol|cetamol)
"""
HEALTH_WORDS = re.compile(r"(?i)(?<![\w-])(?:" + re.sub(r"\n", "", _HEALTH).strip()
                          + r")(?![\w-])(?! (?:awareness|research|charity|foundation|clinic|prices|leaflets|law|week|day|month)\b| in the (?:market|economy|housing))")
