"""One-off: appends the expanded selection to data/dishes.json (kept for traceability).
Format: code | kinds | meals | south(1/0) | region(south/north/pan)"""
import json, pathlib
p = pathlib.Path("data/dishes.json")
d = json.loads(p.read_text(encoding="utf-8"))
have = {r[0] for r in d["indb"]}
B, L, D, S = "breakfast", "lunch", "dinner", "snack"
rows = """
ASC047|tiffin|breakfast|0|north
ASC048|tiffin|breakfast|0|pan
ASC058|tiffin|breakfast|0|pan
ASC059|tiffin|breakfast|0|pan
ASC062|tiffin|breakfast|0|pan
BFP041|tiffin|breakfast,dinner|1|south
BFP044|tiffin|breakfast|0|pan
BFP147|tiffin|breakfast,dinner|1|south
BFP150|tiffin|breakfast,dinner|1|south
BFP151|tiffin|breakfast,dinner|1|south
ASC147|tiffin|breakfast,dinner|1|south
ASC461|tiffin|breakfast,dinner|0|north
ASC462|tiffin|breakfast,dinner|0|pan
OSR100|tiffin|breakfast,dinner|0|north
BFP570|tiffin|breakfast,dinner|0|north
BFP580|tiffin|breakfast,dinner|0|pan
OSR104|tiffin|breakfast,dinner|0|north
ASC101|tiffin|breakfast|0|north
ASC102|tiffin|breakfast|0|north
ASC468|tiffin|breakfast|0|pan
ASC469|tiffin|breakfast|0|pan
ASC484|tiffin|breakfast|0|pan
ASC474|tiffin,snack|breakfast,snack|0|pan
BFP440|tiffin,snack|breakfast,snack|0|pan
BFP439|tiffin,snack|breakfast,snack|0|pan
OSR115|tiffin,snack|breakfast,snack|0|pan
OSR110|tiffin|breakfast|1|south
ASC150|staple|lunch,dinner|0|north
ASC472|staple|lunch,dinner|0|pan
BFP575|staple|lunch,dinner|0|pan
OSR099|onepot|lunch,dinner|1|south
BFP576|onepot|lunch,dinner|0|pan
ASC114|onepot|lunch,dinner|0|pan
ASC116|onepot|lunch,dinner|0|pan
ASC117|onepot|lunch,dinner|0|pan
ASC118|onepot|lunch,dinner|0|north
ASC119|onepot|lunch,dinner|0|pan
ASC120|onepot|lunch,dinner|0|north
ASC121|onepot|lunch,dinner|0|pan
BFP134|onepot|lunch,dinner|0|pan
BFP136|onepot|lunch,dinner|0|pan
BFP137|onepot|lunch,dinner|0|pan
BFP138|onepot|lunch,dinner|0|pan
ASC122|onepot|lunch,dinner|0|north
BFP141|onepot|lunch,dinner|0|north
OSR145|onepot|lunch,dinner|0|north
ASC152|curry|lunch,dinner|0|north
ASC153|curry|lunch,dinner|0|north
ASC154|curry|lunch,dinner|0|north
ASC156|curry|lunch,dinner|0|pan
ASC157|curry|lunch,dinner|0|pan
ASC158|curry|lunch,dinner|0|north
ASC159|curry|lunch,dinner|0|north
ASC160|curry|lunch,dinner|0|north
ASC169|curry|lunch,dinner|0|north
BFP166|curry|lunch,dinner|0|pan
BFP170|curry|lunch,dinner|1|south
BFP171|curry|lunch,dinner|0|north
BFP174|curry|lunch,dinner|0|north
BFP178|curry|lunch,dinner|0|pan
BFP179|curry|lunch,dinner|0|north
BFP185|curry|lunch,dinner|0|north
OSR139|curry|lunch,dinner|0|north
OSR142|curry|lunch,dinner|0|pan
OSR143|curry|lunch,dinner|1|south
OSR144|curry|lunch,dinner|0|north
OSR155|curry|lunch,dinner|0|north
OSR154|curry|lunch,dinner|0|pan
ASC171|side|lunch,dinner|0|north
ASC173|side|lunch,dinner|0|pan
ASC174|side|lunch,dinner|0|north
ASC175|side|lunch,dinner|0|north
ASC177|side|lunch,dinner|0|north
ASC180|side|lunch,dinner|1|south
ASC181|side|lunch,dinner|1|south
ASC182|side|lunch,dinner|1|south
ASC183|side|lunch,dinner|1|south
ASC184|side|lunch,dinner|0|north
ASC186|side|lunch,dinner|0|pan
ASC190|curry|lunch,dinner|0|north
ASC191|curry|lunch,dinner|0|north
ASC192|curry|lunch,dinner|0|north
ASC193|curry|lunch,dinner|0|north
ASC195|curry|lunch,dinner|0|north
ASC196|curry|lunch,dinner|0|north
ASC216|curry|lunch,dinner|0|north
ASC217|curry|lunch,dinner|0|north
ASC218|curry|lunch,dinner|0|pan
ASC221|curry|lunch,dinner|0|north
ASC226|curry|lunch,dinner|0|north
BFP205|curry|lunch,dinner|0|north
BFP206|curry|lunch,dinner|0|pan
BFP207|curry|lunch,dinner|0|north
BFP208|curry|lunch,dinner|0|pan
BFP239|curry|lunch,dinner|0|pan
BFP257|side|lunch,dinner|0|north
BFP258|side|lunch,dinner|0|north
BFP263|side|lunch,dinner|0|pan
BFP264|side|lunch,dinner|0|pan
BFP266|side|lunch,dinner|0|north
BFP269|side|lunch,dinner|0|pan
BFP273|side|lunch,dinner|0|pan
BFP274|side|lunch,dinner|0|pan
BFP276|side|lunch,dinner|0|north
BFP277|side|lunch,dinner|0|north
BFP278|side|lunch,dinner|0|pan
BFP279|side|lunch,dinner|0|pan
OSR078|side|lunch,dinner|0|pan
OSR079|side|lunch,dinner|0|pan
ASC227|curry|lunch,dinner|0|north
ASC228|curry|lunch,dinner|0|north
ASC241|curry|lunch,dinner|0|north
ASC243|curry|lunch,dinner|0|north
ASC249|curry|lunch,dinner|0|pan
ASC251|curry|lunch,dinner|0|north
ASC252|curry|lunch,dinner|0|north
BFP212|curry|lunch,dinner|0|pan
BFP216|curry|lunch,dinner|0|pan
BFP220|curry|lunch,dinner|0|pan
BFP223|curry|lunch,dinner|0|north
BFP222|curry|lunch,dinner|0|north
BFP194|curry|lunch,dinner|0|north
ASC233|curry|lunch,dinner|0|north
ASC229|curry|lunch,dinner|0|north
OSR066|curry|lunch,dinner|0|north
OSR064|curry|lunch,dinner|0|north
BFP201|curry|lunch,dinner|0|pan
OSR069|curry|lunch,dinner|0|pan
OSR071|tiffin|breakfast,dinner|0|pan
OSR072|tiffin|breakfast,dinner|0|pan
BFP052|tiffin|breakfast,dinner|0|north
OSR086|side|lunch,dinner|0|pan
ASC270|side|lunch,dinner|0|pan
ASC271|side|lunch,dinner|0|pan
ASC272|side|lunch,dinner|0|pan
ASC274|side|lunch,dinner|0|pan
ASC275|side|lunch,dinner|0|pan
BFP316|side|lunch,dinner|0|pan
BFP318|side|lunch,dinner|0|pan
BFP321|side|lunch,dinner|0|pan
OSR088|side|lunch,dinner|0|pan
OSR089|side|lunch,dinner|0|pan
OSR090|side|lunch,dinner|0|pan
ASC261|side|lunch,dinner|0|pan
BFP299|side|lunch,dinner|0|pan
OSR092|side|lunch,dinner|0|pan
ASC385|tiffin_side|breakfast,dinner|1|south
OSR080|tiffin_side|breakfast,dinner|1|south
BFP448|tiffin_side|breakfast,dinner|1|south
BFP450|tiffin_side|breakfast,dinner|1|south
ASC387|tiffin_side|breakfast,dinner|0|pan
BFP442|tiffin_side|breakfast,dinner|1|south
BFP443|tiffin_side|breakfast,dinner|0|pan
OSR098|tiffin_side|breakfast,dinner|0|pan
BFP445|tiffin_side|breakfast,dinner|0|pan
ASC079|side|lunch,dinner|0|pan
ASC480|side|lunch,dinner|0|pan
OSR130|side|lunch,dinner|0|pan
OSR132|side|lunch,dinner|0|pan
OSR137|side|lunch,dinner|0|pan
OSR138|side|lunch,dinner|0|pan
OSR156|side|lunch,dinner|0|pan
BFP072|side|lunch,dinner|0|pan
OSR135|side|lunch,dinner|0|pan
ASC054|snack|snack|0|pan
OSR102|snack|snack|0|north
ASC475|snack|snack|0|pan
ASC477|snack|snack|0|pan
ASC485|snack|snack|0|pan
ASC253|snack|snack|0|pan
ASC481|snack|snack|0|pan
ASC492|snack|snack|0|pan
""".strip().splitlines()
new = 0
for line in rows:
    code, kinds, meals, south, region = line.split("|")
    if code in have:
        continue
    d["indb"].append([code, kinds, meals, int(south), region]); new += 1
# region for the original rows is derived in the build script
USDA = [
 # description, display name, kinds, meals, south, grams, region
 ("Millet, cooked","Millet, cooked","ingredient","snack",1,100),
 ("Sorghum grain","Sorghum (jowar), whole grain","ingredient","snack",1,100),
 ("Amaranth grain, cooked","Amaranth, cooked","ingredient","snack",0,100),
 ("Buckwheat groats, roasted, cooked","Buckwheat, cooked","ingredient","snack",0,100),
 ("Barley, pearled, cooked","Barley, cooked","ingredient","snack",0,100),
 ("Rice, brown, long-grain, cooked (Includes foods for USDA's Food Distribution Program)","Brown rice, cooked","ingredient","snack",1,100),
 ("Rice, white, long-grain, regular, enriched, cooked","White rice, cooked","ingredient","snack",1,100),
 ("Bulgur, cooked","Bulgur (broken wheat), cooked","ingredient","snack",0,100),
 ("Quinoa, cooked","Quinoa, cooked","ingredient","snack",0,100),
 ("Lentils, mature seeds, cooked, boiled, without salt","Lentils (masoor), boiled","ingredient","snack",0,100),
 ("Chickpeas (garbanzo beans, bengal gram), mature seeds, cooked, boiled, without salt","Chickpeas, boiled","ingredient","snack",0,100),
 ("Pigeon peas (red gram), mature seeds, cooked, boiled, without salt","Pigeon peas (toor), boiled","ingredient","snack",1,100),
 ("Cowpeas, common (blackeyes, crowder, southern), mature seeds, cooked, boiled, without salt","Cowpeas (lobia), boiled","ingredient","snack",1,100),
 ("Mung beans, mature seeds, cooked, boiled, without salt","Mung beans, boiled","ingredient","snack",1,100),
 ("Spinach, raw","Spinach, raw","ingredient","snack",1,100),
 ("Okra, cooked, boiled, drained, without salt","Okra (lady's finger), boiled","ingredient","snack",1,100),
 ("Pumpkin, raw","Pumpkin, raw","ingredient","snack",1,100),
 ("Cabbage, raw","Cabbage, raw","ingredient","snack",0,100),
 ("Carrots, raw","Carrot, raw","ingredient","snack",0,100),
 ("Cauliflower, raw","Cauliflower, raw","ingredient","snack",0,100),
 ("Broccoli, raw","Broccoli, raw","ingredient","snack",0,100),
 ("Beets, raw","Beetroot, raw","ingredient","snack",0,100),
 ("Cucumber, with peel, raw","Cucumber, raw","ingredient","snack",1,100),
 ("Tomatoes, red, ripe, raw, year round average","Tomato, raw","ingredient","snack",1,100),
 ("Radishes, raw","Radish, raw","ingredient","snack",0,100),
 ("Eggplant, raw","Brinjal (eggplant), raw","ingredient","snack",1,100),
 ("Onions, raw","Onion, raw","ingredient","snack",0,100),
 ("Drumstick pods, raw","Drumstick (murungai), raw","ingredient","snack",1,100),
 ("Mustard greens, raw","Mustard greens, raw","ingredient","snack",0,100),
 ("Coriander (cilantro) leaves, raw","Coriander leaves, raw","ingredient","snack",0,100),
 ("Peas, green, raw","Green peas, raw","ingredient","snack",0,100),
 ("Beans, snap, green, raw","Green beans, raw","ingredient","snack",1,100),
 ("Mangos, raw","Mango, ripe","snack","snack",1,100),
 ("Pineapple, raw, all varieties","Pineapple","snack","snack",1,100),
 ("Grapes, red or green (European type, such as Thompson seedless), raw","Grapes","snack","snack",0,100),
 ("Plums, raw","Plum","snack","snack",0,100),
 ("Lemons, raw, without peel","Lemon, raw","ingredient","snack",1,50),
 ("Melons, cantaloupe, raw","Muskmelon (cantaloupe)","snack","snack",0,100),
 ("Jackfruit, raw","Jackfruit, raw","snack","snack",1,100),
 ("Dates, medjool","Dates (medjool)","snack","snack",0,30),
 ("Figs, dried, uncooked","Dried figs","snack","snack",0,30),
 ("Yogurt, plain, low fat","Plain low-fat curd (yogurt)","snack","snack",1,100),
 ("Egg, whole, cooked, hard-boiled","Hard-boiled egg (USDA)","ingredient","snack",0,50),
 ("Tofu, raw, regular, prepared with calcium sulfate","Tofu, regular","ingredient","snack",0,100),
 ("Chicken, broilers or fryers, breast, meat only, cooked, roasted","Chicken breast, roasted","ingredient","snack",0,100),
]
d["usda"] = [r for r in d["usda"]] + [list(r) for r in USDA if list(r)[0] not in {x[0] for x in d["usda"]}]
d["note"] = d["note"] + (" Expanded selection: more INDB recipes (5th value = region: south/north/pan) and USDA SR Legacy foods. "
  "Kind 'ingredient' = a single food, not a prepared dish, and is never placed in a meal on its own; it can still match 'ingredients I have'. "
  "A region of 'pan' means no single region is claimed.")
p.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
print("indb", len(d["indb"]), "usda", len(d["usda"]), "new indb", new)
