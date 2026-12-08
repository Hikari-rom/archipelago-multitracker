# Compatibilité des jeux

Archipelago **0.6.7** (sources), Universal Tracker **Tracker_v0.3.0**, sur Raspberry Pi 5 (aarch64, Python 3.13).

Colonnes :
- **se charge** : le monde s'enregistre sous son nom de jeu (`scripts/check_apworlds.py`).
- **génère** : génération solo headless depuis le template d'options par défaut (`scripts/testenv/solo_check.py`).
- **niveau 1** : suivi générique validé contre un serveur local (`tests/test_level1_all22.py` : seed à 22 slots,
  noms résolus via le datapackage, compteurs identiques à ceux d'un vrai client).
- **UT sans yaml** : le monde déclare `ut_can_gen_without_yaml` (régénération à partir du `slot_data` seul).
- **UT avec yaml** : la logique est juste en régénérant le monde depuis le yaml du joueur (+ `slot_data`).
- **validé** : (1) comparaison de référence à chaque sphère avec le multiworld complet de génération, sur N seeds
  aux options tirées au hasard (`scripts/testenv/validate_logic.py`, outil dans un process séparé, `slot_data`
  passé comme par le réseau) ; (2) bout en bout : le bot ne coche que ce que l'API annonce en logique jusqu'au but
  de tous les slots (`tests/test_logic_e2e.py`). « logique » = `logic: true` dans `config/apworlds.yaml`.

Légende : ✅ oui · ❌ non · ⚠️ partiel · ⏳ pas encore testé · — sans objet

| Jeu | Version apworld | Se charge sur 0.6.7 | Génère en headless | Niveau 1 OK | UT sans yaml | UT avec yaml | Validé par test | Notes |
|---|---|---|---|---|---|---|---|---|
| Celeste (Open World) | core 0.6.7 | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ 10/10 seeds + e2e | Yaml nécessaire. Logique activée. Les options de logique (roomsanity, zone du but, fraises requises…) viennent du slot_data : un yaml d'une autre room marche aussi (validé 9/9, adaptateur `_celeste`) ; seule `goal_area_checkpointsanity` vient encore du yaml |
| Kingdom Hearts 2 | core 0.6.7 | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ 5/5 + e2e | Yaml nécessaire. Logique activée |
| Jak and Daxter: The Precursor Legacy | core 0.6.7 | ✅ | ✅ | ✅ | ❌ | ✅ (crochet) | ✅ 5/5 + 3/3 (D35) + e2e | Yaml nécessaire. Logique activée. Toutes les Power Cells reçues comptent, filler comprises (`_jak1_received`, D35) |
| The Wind Waker HD | Teotia444/twwhd-apworld `main` @ c2188264 (version de la room) | ✅ | ✅ | ✅ | ❌ | ✅ (adaptateur) | ✅ 7/7 + e2e (v1.0.2) ; 4/4 yaml de Romain + 4/4 aléatoires (`main`) | Adaptateur : entrées depuis `slot_data`, donjons requis déduits des locations. Releases « beta » uniquement, pas de manifeste ; la room a été générée avec `main` (Auction 100 Rupee, Dampa Pig Minigame). Distinct de « The Wind Waker » (core) |
| Super Mario 64 (sm64ex) | core 0.6.7 | ✅ | ✅ | ✅ | ❌ | ✅ (adaptateur) | ✅ 6/6 + e2e | Adaptateur : `AreaRando` du `slot_data`. Logique activée |
| Super Mario Odyssey | mdietz94/smo_archipelago v1.5.3 | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ 5/5 comparables + e2e (D33 : 2/2 comparables + e2e) | Nom de jeu **« Spicy Meatball Overdrive »**. Sa génération n'est pas reproductible d'un process à l'autre (ordre de remplissage) : certains runs de validation sont « non comparables », sans effet sur la logique. Les lunes rétrogradées en useful par le monde comptent quand même pour quitter un royaume, comme dans le jeu (D33). Logique activée |
| Ori and the Blind Forest | c-ostic/Archipelago v0.4.2 | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ 8/8 + e2e | Logique activée |
| Ori and the Will of the Wisps | Satisha10/APwotw_release v0.6.5 | ✅ | ✅ | ✅ | ✅ (incomplet) | ✅ yaml + slot_data | ✅ 5/5 yaml de Romain + e2e ; ⚠️ 3/4 aléatoires | Le `slot_data` ne couvre pas toutes les options : régénération depuis le yaml + `slot_data`. Adaptateurs : bug du spawn (coût des portes à keystones faux, aussi dans UT) et « Spawn item » en double. Avec certaines options aléatoires, quelques locations atteignables ne sont pas montrées (sous-estimation, jamais de location hors logique). Logique activée |
| Balatro | BurndiL/BalatroAP v0.1.9f | ✅ | ✅ | ✅ | ❌ | ✅ (adaptateur) | ✅ 5/5 aléatoires + 5/5 yaml de Romain + e2e | Adaptateur : decks, mises et lots de jokers rejoués depuis `slot_data`. Yaml nécessaire. Logique activée |
| Slay the Spire | cjmang/StS-AP-World 2.3.5 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ + e2e | Logique activée |
| Kingdom Hearts: Birth by Sleep Final Mix | gaithernOrg/ArchipelagoKHBBS 0.2.0 | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ 8/8 + e2e | Nom « Kingdom Hearts Birth by Sleep ». Logique activée |
| Jak 3 | Blake645/Archipelago 2.1.0 | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ 8/8 + e2e | Logique activée |
| The Legend of Zelda: Phantom Hourglass | carrotinator/Archipelago ph-v0.10.1 | ✅ | ✅ | ✅ | ✅ | ✅ (adaptateur) | ✅ 4/4 aléatoires + 5/5 yaml de Romain + e2e | Nom « The Legend of Zelda - Phantom Hourglass ». Adaptateur : entrées de `slot_data["er_pairings"]` connectées, règles de clés du générateur (pas la variante prudente d'UT). Logique activée |
| Pokémon Platinum | ljtpetersen/platinum_archipelago v0.2.2 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ + e2e | Nom « Pokemon Platinum ». Beaucoup d'options aléatoires ne génèrent pas. Logique activée |
| Pokémon Black and White | BlastSlimey/PokemonBWAP 0.3.37 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ + e2e | Nom « Pokemon Black and White ». Logique activée |
| PokéPark Wii: Pikachu's Adventure | Mekurushi/Archipelago_Pokepark 1.2.8 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ 5/5 aléatoires + 6/6 yaml de Romain + e2e | Nom « PokePark ». Stub `dolphin_memory_engine`. Pas d'adaptateur nécessaire. Logique activée |
| Ratchet & Clank 2 | evilwb/APRac2 v0.6.4 | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ + e2e | Pas de manifeste. Logique activée |
| Ratchet & Clank 3 | Taoshix/Archipelago-RaC3 v0.6.0 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ + e2e | Nom « Ratchet and Clank 3 ». Logique activée |
| AEMinecraft | KuroLynx/AEMinecraft v0.7.0-rc.5 (version de la room) | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ + e2e m7a (rc.5) ; 2/2 yaml de Romain + 5/5 aléatoires (0.7.0-rc.5, 2026-10-24) | Checksum de la room (`0741e682`) = rc.5 ; rc.2 à rc.4 donnent `132fdeb8` (logique coupée par D12 jusqu'au 2026-10-24). Logique activée |
| The Binding of Isaac: Repentance | NaveTK/Archipelago v0.4.3 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ + e2e | Nom « The Binding of Isaac Repentance ». Logique activée |
| Mario Kart Wii | toent/Archipelago-MKWii v0.3.1 | ✅ | ✅ | ✅ | ✅ | ✅ (adaptateur) | ✅ 5/5 + e2e | Adaptateur : coupes/persos/véhicules de départ et options depuis `slot_data`. Logique activée |
| The Legend of Zelda: Ocarina of Time | core 0.6.7 | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ 0/5 | **Logique impossible sans spoiler** : les récompenses de donjon (pierres/médaillons, y compris celle de la Poche de Link) sont des événements sans adresse placés au hasard ; ni le `slot_data` ni le serveur ne les transmettent. La régénération les place autrement → écarts dès la sphère 0, même avec les options par défaut. Niveau 1 seulement |

## Autres jeux de la room (M14, jeux core d'AP 0.6.7, joués par d'autres)

Version identique à la room vérifiée par `scripts/room_inventory.py` (voir `docs/COMPAT-room.md`). Aucun de ces mondes
ne sait se reconstruire depuis le seul `slot_data` (Satisfactory le peut, mais avec une logique fausse) : la logique demande le **yaml du joueur**
(clé `yaml` du slot). Validation : 3 seeds aux options aléatoires (`campaign.sh 3`, runs 501–503) + lot `m14`.

| Jeu | Validation | Logique | Notes |
|---|---|---|---|
| The Witness, Risk of Rain 2, Terraria, Undertale, A Short Hike, Inscryption, shapez, Raft, Civilization VI, Paint | ✅ 3/3 + e2e `m14` | activée (yaml) | |
| VVVVVV | ✅ 8/8 + e2e `m14b` | activée (yaml) | adaptateur : zones et coûts mélangés avec `multiworld.random`, rejoués depuis `slot_data` (`AreaRando`, `AreaCostRando`) |
| Overcooked! 2 | ✅ 5/5 + e2e `m14b` | activée (yaml) | adaptateur : cuisines mélangées (`shuffle_level_order`), ordre rejoué depuis `slot_data["CustomLevelOrder"]` |
| Hollow Knight | ✅ 5/5 + e2e `m14b` | activée (yaml) | adaptateur : coûts d'encoches des charmes et coûts des locations (CostSanity) tirés au hasard, rejoués depuis `slot_data` (`notch_costs`, `location_costs`) |
| Subnautica | ✅ 4/4 + e2e `m14b` | activée (yaml) | adaptateur : créatures à scanner tirées au hasard, rejouées depuis `slot_data["creatures_to_scan"]`. `creature_scan_logic` n'est pas dans le `slot_data` : le yaml doit le fixer (pas `random`) |
| Stardew Valley | ✅ 6/8 (2 retards d'un point) + e2e `m14b` | activée (yaml) | crochet sur les items reçus : Stardew ne compte dans « items de progression reçus » (mois vécus, % de progression) que les items progression *avant* le remplissage, alors qu'un item reçu est recréé depuis son nom. Chaque copie reçue prend la valeur d'une copie du pool régénéré, la plus basse d'abord. Limite : quand des copies d'un même nom diffèrent (saplings, dernier Trash Can, Qi Gems), le serveur ne dit pas laquelle a été reçue (`skip_balancing` n'est pas transmis) → retard possible d'un point de pourcentage, jamais d'avance (si la régénération reproduit le pool d'items de la génération) |
| Factorio | ✅ 7/7 sans avance (`--lower-bound`) + e2e `m28` | activée (yaml), **minorée** (D32) | pas de `fill_slot_data` : packs des recherches, arbre et recettes tirés au hasard, écrits seulement dans le mod du jeu. Adaptateur `_factorio` : locations rejouées depuis la liste du slot, recettes tirées remplacées par tous les ingrédients possibles, chaque recherche `AP-N-…` exige tous les packs jusqu'au palier N ; une recherche `AP-N-…` faite prouve le pack N. Jamais en avance ; exact sans recettes tirées et avec arbre `single` + mix 0/100 ; sinon en retard (35–50 % des checks en logique trouvés avec recettes tirées, 22–31 % avec le yaml de la room, mesure par sphère qui ignore la preuve par les checks). Sablier « Logique minorée » dans l'interface |
| Satisfactory | ✅ 8/8 + e2e `m14b` | activée (**yaml obligatoire**) | le `slot_data` n'a pas les options de placement des bâtiments (MAM, AWESOME, splitters…) : régénération yaml du joueur + `slot_data` ; sans yaml, « logique indisponible ». Adaptateur : en mode Universal Tracker le monde ouvre les paliers 1–2 du Hub sans les bâtiments exigés à la génération ; les régions sont construites comme à la génération |
| TUNIC | voir « Jeux de la room 2026-10 » | activée, v0.2.14 | apworld 5.0.2 à la place du core 0.6.7 (D28) |

Apworlds non core de la room, installés à une release dont le checksum est celui de la room (plusieurs releases
partagent souvent le même datapackage : la plus récente est prise, la version exacte de la room reste inconnue).
« Sans yaml » : Universal Tracker reconstruit le monde depuis le `slot_data` seul, la logique marche donc aussi pour
les slots des autres joueurs.

| Jeu | Source | Validation | Logique |
|---|---|---|---|
| Mario Kart Double Dash | aXu-AP/archipelago-double-dash v1.0.1 | ✅ 3/3 + e2e `m14b` sans yaml | activée, sans yaml |
| Archipeladoku | galdiuz/archipeladoku v2026.09.26 | ✅ 3/3 + e2e sans yaml | activée, sans yaml |
| Lego Star Wars: The Complete Saga | Mysteryem/Archipelago-TCS v1.4.4 | ✅ 3/3 + e2e sans yaml | activée, sans yaml |
| Outer Wilds | Ixrec/OuterWildsArchipelagoRandomizer v1.3.0 | ✅ 3/3 + e2e sans yaml | activée, sans yaml |
| Portal 2 | GlassToadstool/Portal2ArchipelagoMod 0.8.2 | ✅ 3/3 + e2e sans yaml | activée, sans yaml (dépendance `attrs` ajoutée à `bootstrap.sh`) |
| Haste | WritingHusky/haste_apworld v0.5.1 | ✅ 2/2 (+1 génération impossible) + e2e | activée (yaml) |
| Lethal Company | T0r1nn/APLC v0.7.13 | ✅ 8/8 + e2e `m14b` | activée (yaml) ; adaptateur : lune de départ (option « randomize ») reprise de l'inventaire de départ reçu (location −2), carte scraps → lunes (`modify_scrap_spawns`) reprise de `slot_data["moon_to_scrap_map"]` |

Non trouvés ou sans release `.apworld` correspondant au checksum de la room : PEAK, R.E.P.O, A Dance of Fire and Ice,
ArchipelaCode, Bloons TD6, Burnout Paradise Remastered, Clair Obscur Expedition 33, Cookie Clicker, et les jeux à
1 slot (non cherchés).

Les versions effectivement téléchargées (avec sha256) sont dans `config/apworlds.lock.yaml`.
Validation avec les vrais yamls de Romain : `validate_logic.py "<jeu>" --yaml config/players/romain/<fichier>`
(ses options, tirages aléatoires compris, sur des seeds différentes).

Résultats bruts des campagnes : `test-output/logs/campaign.summary` et `test-output/logic_validation/` (non commités).

## Jeux de la room 2026-10 (M24, D26–D27)

Apworlds à la version exacte de la room (même sha256 que le fichier du générateur, ou `source: user` : importé
depuis l'Archipelago du joueur, D27). Validation : 3 runs aux options aléatoires (campagne), puis 2 runs avec le yaml
de chaque joueur de la room (yamls gardés hors du dépôt), puis bout en bout. Un lot de 5 jeux par version `v0.2.N`.

| Jeu | Apworld | Validation | Logique | Notes |
|---|---|---|---|---|
| The Wind Waker | core 0.6.7 | ✅ aléatoires + 2/2 yaml de la room + e2e `m24a` | activée (yaml), v0.2.1 | adaptateur `_tww` (entrées depuis `slot_data`, donjons requis déduits des locations, comme TWW HD). Cartes mélangées (`randomize_charts`) : logique indisponible, le serveur n'envoie pas où mène chaque carte |
| R.E.P.O | Automagic00 0.4.4 | ✅ 3/3 + 6/6 yaml (3 joueurs) + e2e `m24a` | activée (yaml), v0.2.1 | |
| PEAK | importé (`source: user`) | ✅ 3/3 + 6/6 yaml (3 joueurs) + e2e `m24a` | activée (yaml), v0.2.1 | adaptateur `_peak` : biomes de `loot_sanity` tirés dans `set_rules`, rejoués depuis `slot_data["loot_biome_assignments"]` |
| Slime Rancher | SWCreeperKing v0.3.2.1 | ✅ 3/3 + 4/4 yaml + 2/2 sans yaml + e2e `m24a` (sans yaml) | activée, v0.2.1 | se reconstruit depuis le seul `slot_data` |
| Clair Obscur Expedition 33 | Demorck v0.4.3 | ✅ 3/3 + 4/4 yaml + e2e `m24a` | activée (yaml), v0.2.1 | une option n'a que des valeurs « random » : les yamls de test gardent sa valeur par défaut |
| ArchipelaCode | importé (`source: user`) | ✅ 3/3 + 4/4 yaml (2 joueurs) + e2e `m24b` | activée (yaml), v0.2.2 | adaptateur `_archipelacode` : problèmes tirés au hasard, rejoués depuis `slot_data["regions"]` ; le langage vient du yaml. `included_languages` est une liste de classe partagée par tous les mondes : l'adaptateur en donne une à chaque monde |
| Cookie Clicker | importé (`source: user`) | ✅ 2/2 + 4/4 yaml (2 joueurs) + e2e `m24b` | activée (yaml), v0.2.2 | sa location de victoire s'appelle « Victory location » dans le monde et « Victory Location » dans le datapackage |
| A Dance of Fire and Ice | importé (`source: user`) | ✅ 3/3 + 4/4 yaml (2 joueurs) + e2e `m24b` | activée (yaml), v0.2.2 | |
| Bloons TD6 | importé (`source: user`) | ✅ 3/3 + 4/4 yaml (2 joueurs) + 2/2 sans yaml + e2e `m24b` (sans yaml) | activée, v0.2.2 | se reconstruit depuis le seul `slot_data` |
| Blue Prince | importé (`source: user`) | ✅ 3/3 + 4/4 yaml (2 joueurs) + e2e `m24b` | activée (yaml), v0.2.2 | |
| Trackmania | SerialBoxes v1.3.2 | ✅ 3/3 + 2/2 yaml + e2e `m24c` | activée (yaml), v0.2.3 | adaptateur `_trackmania` : nombre de circuits par série tiré au hasard, rejoué depuis `slot_data["SeriesData"]` |
| Slime Rancher 2 | Rhelys v0.15.0 | ✅ 3/3 + 2/2 yaml + e2e `m24c` | activée (yaml), v0.2.3 | adaptateur `_slime_rancher_2` : checks de la boutique tirés au hasard (pris dans les locations du slot), vagues du catalogue et objectif de plorts depuis `slot_data` |
| Deep Rock Galactic | Cousinit117 0.20 (fichier de la release remplacé sur GitHub le 2026-11-29 : à importer depuis son Archipelago) | ✅ 3/3 + 2/2 yaml + e2e `m24c` | activée (yaml), v0.2.3 | adaptateur `_deep_rock_galactic` : locations retirées avec le `random` global (pièges désactivés, classes…) ; on garde celles du slot |
| The Farmer Was Replaced | seadoggie001 v0.0.9-beta | ✅ 3/3 + 2/2 yaml + e2e `m24c` | activée (yaml), v0.2.3 | adaptateur `_tfwr` : coût des cultures tiré au hasard (et écrit dans la table partagée), rejoué depuis `slot_data["crops.*"]` |
| Don't Starve Together | importé (`source: user`) | ✅ 5/5 + 2/2 yaml + e2e `m24c` | activée (yaml), v0.2.3 | adaptateur `_dont_starve_together` : boss requis (`slot_data["goal_locations"]`) et locations de recherche (celles du slot) ; crochet des items reçus : les items en trop mis dans l'inventaire de départ gardent leur classification du pool (`create_item` les ferait tous « progression ») |
| Burnout Paradise Remastered | importé (`source: user`) | ✅ 3/3 + 4/4 yaml (2 joueurs) + 2/2 sans yaml + e2e `m24d` (sans yaml) | activée, v0.2.4 | se reconstruit depuis le seul `slot_data` |
| Geometry Dash | importé (`source: user`) | ✅ 3/3 + 4/4 yaml (2 joueurs) + e2e `m24d` | activée (yaml), v0.2.4 | |
| 2048 | Ishigh1 2048-1.1.3 | ✅ 3/3 + 2/2 yaml + e2e `m24d` | activée (yaml), v0.2.4 | aucune option |
| Baldur's Gate 3 | zane31415 v0.7.2 | ✅ 3/3 + 2/2 yaml + 2/2 sans yaml + e2e `m24d` (sans yaml) | activée, v0.2.4 | se reconstruit depuis le seul `slot_data` |
| Big Walk | Grizfreak 1.0.1 (dépôt supprimé de GitHub le 2026-11-24 : à importer depuis son Archipelago) | ✅ 3/3 + 2/2 yaml + 2/2 sans yaml + e2e `m24d` (sans yaml) | activée, v0.2.4 | se reconstruit depuis le seul `slot_data` |
| ClusterTruck | Nullctipus 1.3.2 | ✅ 3/3 + 2/2 yaml + e2e `m24e` | activée (yaml), v0.2.5 | |
| Cyberpunk 2077 | importé (`source: user`) | ✅ 3/3 + 2/2 yaml + e2e `m24e` | activée (yaml), v0.2.5 | |
| Dead Rising Deluxe Remaster | importé (`source: user`) | ✅ 3/3 + 2/2 yaml + e2e `m24e` | activée (yaml), v0.2.5 | |
| Dome Keeper | Arrcival v1.3.0 | ✅ 3/3 + 2/2 yaml + e2e `m24e` | activée (yaml), v0.2.5 | |
| Donut County | 1e1001 v0.2.0-preview.3 | ✅ 3/3 + 2/2 yaml + 2/2 sans yaml + e2e `m24e` (sans yaml) | activée, v0.2.5 | se reconstruit depuis le seul `slot_data` |
| DREDGE | importé (`source: user`) | ✅ 3/3 + 2/2 yaml + e2e `m24f` | activée (yaml), v0.2.6 | |
| Enter The Gungeon | importé (`source: user`) | ✅ 3/3 + 2/2 yaml + e2e `m24f` | activée (yaml), v0.2.6 | |
| Fall Guys | ninpalk 0.0.2 | ✅ 3/3 + 2/2 yaml + e2e `m24f` | activée (yaml), v0.2.6 | |
| Fez | nhyldmar v0.6.1 | ✅ 3/3 + 2/2 yaml + e2e `m24f` | activée (yaml), v0.2.6 | |
| Hades | NaixGames 0.16.3 | ✅ 3/3 + 2/2 yaml + e2e `m24f` | activée (yaml), v0.2.6 | |
| Hades2Rogue | BrittisH39 v0.10.0 | ✅ 3/3 + 2/2 yaml + 2/2 sans yaml + e2e `m24g` (sans yaml) | activée, v0.2.7 | se reconstruit depuis le seul `slot_data` |
| Keep Talking and Nobody Explodes | GreenPower713 v0.3.0c | ✅ 3/3 + 2/2 yaml + e2e `m24g` | activée (yaml), v0.2.7 | |
| Luigi's Mansion | BootsinSoots V0.6.4 | ✅ 3/3 + 2/2 yaml + 2/2 sans yaml + e2e `m24g` (sans yaml) | activée, v0.2.7 | se reconstruit depuis le seul `slot_data` |
| Nine Sols | Ixrec 0.6.4 | ✅ 3/3 + 2/2 yaml + 2/2 sans yaml + e2e `m24g` (sans yaml) | activée, v0.2.7 | se reconstruit depuis le seul `slot_data` |
| Nodebuster | josephwhite v0.1.3 | ✅ 3/3 + 2/2 yaml + e2e `m24g` | activée (yaml), v0.2.7 | |
| Peggle Deluxe | SerpentAI peggle-deluxe-v2.2.1 | ✅ 3/3 + 2/2 yaml + 2/2 sans yaml + e2e `m24h` (sans yaml) | activée, v0.2.8 | se reconstruit depuis le seul `slot_data` |
| Peggle Nights | SerpentAI peggle-nights-v2.0.0 | ✅ 3/3 + 2/2 yaml + 2/2 sans yaml + e2e `m24h` (sans yaml) | activée, v0.2.8 | se reconstruit depuis le seul `slot_data` |
| Powerwash Simulator | SWCreeperKing v0.5.14 | ✅ 3/3 + 2/2 yaml + 2/2 sans yaml + e2e `m24h` (sans yaml) | activée, v0.2.8 | se reconstruit depuis le seul `slot_data` |
| Stray | importé (`source: user`) | ✅ 3/3 + 2/2 yaml + e2e `m24h` | activée (yaml), v0.2.8 | |
| Super Meat Boy | importé (`source: user`) | ✅ 3/3 + 2/2 yaml + e2e `m24h` | activée (yaml), v0.2.8 | |
| TerraNil | nepcore v0.2.1 | ✅ 3/3 + 2/2 yaml + 2/2 sans yaml + e2e `m24i` (sans yaml) | activée, v0.2.9 | se reconstruit depuis le seul `slot_data` |
| Terraria Beta | importé (`source: user`) | ✅ 3/3 + 2/2 yaml + 2/2 sans yaml + e2e `m24i` (sans yaml) | activée, v0.2.9 | demande un client 0.6.200 : sans effet sur l'app (connexion `Tracker` sans jeu), le bot de test s'annonce plus récent |
| Totally Accurate Battle Simulator | duckboycool v0.1.0 | ✅ 3/3 + 2/2 yaml + e2e `m24i` | activée (yaml), v0.2.9 | |
| ULTRAKILL | TRPG0 3.5.6 | ✅ 3/3 + 2/2 yaml + 2/2 sans yaml + e2e `m24i` (sans yaml) | activée, v0.2.9 | se reconstruit depuis le seul `slot_data` |
| Trombone Champ | importé (`source: user`) | ✅ 1/1 généré + 2/2 yaml + e2e `m24i` | activée (yaml), v0.2.9 | beaucoup d'options aléatoires refusées par l'apworld lui-même (`OptionError`) |
| Plants vs. Zombies | dannybonz v1.10.2 | ✅ 1/1 sans plantes bannies + 2/2 yaml + e2e `m24j` (sans yaml) | activée, v0.2.10 | se reconstruit depuis le seul `slot_data` (UT). Plantes bannies par niveau (`randomly_banned_plants_per_level`) : tirées dans `fill_slot_data`, après le placement, donc ignorées par la génération ; l'app les applique comme le jeu et peut être plus stricte qu'elle |
| Cuphead | JKLeckr alpha03l | ✅ 8/8 + 2/2 yaml + e2e `m24j` (sans yaml) | activée, v0.2.10 | se reconstruit depuis `slot_data` (UT) ; adaptateur `_cuphead` : `dlc_kingdice_chalice_checks` absent de `slot_data`, déduit des locations du slot |
| CloverPit | importé (`source: user`) | ✅ 1/1 + 2/2 yaml + e2e `m24j` | activée (yaml), v0.2.10 | génération non reproductible sur certaines seeds aléatoires (NC, sans effet sur la logique) |
| Zuma Deluxe | Movido51 zuma-deluxe-v0.2.0-b | ✅ 2/2 yaml + e2e `m24j` (sans yaml) | activée, v0.2.10 | se reconstruit depuis le seul `slot_data` (UT) ; beaucoup d'options aléatoires refusées par l'apworld lui-même |
| Librarian Tidy Up the Arcane Library | importé (`source: user`) | ✅ 2/2 sans yaml + e2e `m24j` (sans yaml) | activée, v0.2.10 | se reconstruit depuis le seul `slot_data` (UT), le yaml n'est pas lu ; celui de la room (`unlock_mode: booksanity`) ne correspond pas à cette version |
| Spirit Tracks | DayKat st-v0.8.3 | ✅ 9/9 + 2/2 yaml + e2e `m24k` (sans yaml) | activée, v0.2.11 | se reconstruit depuis `slot_data` (UT) ; adaptateur `_tloz_st` : entrées et « événements UT » (stations de tampons...) connectés comme à la génération (`enforce_deferred_connections = "off"`), nombre de sections relu, `tear_size` absent de `slot_data` (les règles acceptent les deux tailles de larmes, un slot n'en a qu'une), pairings de Lost at Sea réécrits pour le client par `fill_slot_data` remis comme à la génération (si les entrées ne sont pas découplées). Génération non reproductible sur certaines seeds (NC) |
| Majora's Mask Recompiled | importé (`source: user`) | ✅ 8/8 + 2/2 yaml + e2e `m24k` | activée (yaml), v0.2.11 | adaptateur `_mm_recomp` : prix des boutiques tirés à la génération, relus dans `slot_data["shop_prices_ints"]` |
| Wikipelago | Dreskn 1.0.3 | ✅ 6/6 + 2/2 yaml + e2e `m24k` | activée (yaml), v0.2.11 | adaptateur `_wikipelago` : round de départ de chaque branche tiré à la génération, relu dans `slot_data["crossroads"]` |
| TUNIC | silent-destroyer 5.0.2, à la place du core (`replaces_core`, D28) | ✅ 5/5 + 4/4 yaml (2 joueurs, dont grass) + 3/3 sans yaml + e2e `m24l` (sans yaml) | activée, v0.2.14 | se reconstruit depuis le seul `slot_data` (UT) ; adaptateur `_tunic` : avec l'entrance rando, UT déconnecte les entrées tant que le client ne les a pas signalées, reconnectées depuis `slot_data` (`enforce_deferred_connections = "off"`) |
| Pokemon Emerald | core 0.6.7 (checksum de la room grâce au tri des fichiers de régions, D28) | ✅ 4/4 + run Pokédex (voir notes) + 2/2 yaml (Pokédex) + e2e `m24l` (sauvages aléatoires, sans Dexsanity) | activée (yaml), v0.2.14 | adaptateur `_pokemon_emerald` : ville de vol gratuit (`free_fly_location`, tirée à la génération) relue dans `slot_data.free_fly_location_id` (corrigé le 2026-11-07 : avant, l'app la tirait à nouveau, d'où des checks en avance, ex. Mossdeep à la sphère 9 de la seed 201) ; entrées de la Terra Cave et de la Marine Cave tirées au hasard et absentes du `slot_data` : jamais ouvertes (Groudon et Kyogre ne comptent pas pour le but `legendary_hunt`, retard seulement). Avec `wild_pokemon` aléatoire, l'espèce de chaque rencontre sauvage est tirée à la génération (absente du `slot_data`) : « Pokedex - X » et le sceau des Regi ne sont jamais en logique (retard, jamais d'avance, signalé par le sablier « Logique minorée », D32 ; vérifié sur toutes les sphères : seuls des « Pokedex - » en retard). Le Dexsanity impose des Pokémon sauvages aléatoires (`OptionError` sinon) : avec lui, le Pokédex n'est jamais en logique |

## Go mode (D34, campagne du 2026-11-07)

`validate_logic.py` compare aussi le go mode à chaque sphère : la victoire doit être en logique pour l'app au même
moment que pour le multiworld complet (« go mode ok »). Une avance est une erreur ; un retard est toléré (« late »).
Campagne : une seed aux options aléatoires (`--first-run 201`) pour chacun des 100 jeux avec logique activée.

- **go mode ok** : 88 jeux, à toutes les sphères.
- **Corrigé pendant la campagne** :
  - Terraria Beta : la victoire est un item posé sur la location du boss de but (avec une adresse, pas un
    événement). Le multiworld complet ne la voit donc qu'une fois le boss battu. L'apworld remplace lui-même la
    condition sous Universal Tracker par « les locations de but sont atteignables », et la référence fait
    maintenant de même (`UT_GOAL_REACHABLE` dans `tests/logic_reference.py`) : 2/2 go mode ok (seeds 201, 202).
  - Pokemon Emerald : ville de vol gratuit rejouée depuis le `slot_data` (voir la ligne du jeu) : 4/4 (201 à 204)
    et `legendary_hunt` avec Groudon et Kyogre (voir D34).
- **En retard (toléré)** : Powerwash Simulator (sous UT, l'apworld lit `goal_level_amount` avec une virgule en
  trop, un tuple : la victoire n'y est jamais vue en logique, ou trop tard). Corrigé le 2026-11-14 par un
  adaptateur (D41) : go mode ok, seeds 901 à 904.
- **Exclu (`go_mode: false`)** : ArchipelaCode (sa victoire compte `state.locations_checked`, les locations d'où
  viennent les items collectés, et non les problèmes résolus par le joueur : sans sens pour l'app, qui collecte
  les items reçus sans leur location).
- **Inconnu (pas de go mode)** : jeux dont le monde ne déclare pas de condition de victoire (le client annonce la
  victoire lui-même) : Deep Rock Galactic, A Dance of Fire and Ice, PEAK, Enter The Gungeon… Fall Guys est
  couvert par sa location de but (`GOAL_LOCATIONS`, « Win a Final Round »).
- **Sans go mode à comparer** : The Wind Waker (seed tirée avec `randomize_charts`, logique refusée par
  conception) ; Hollow Knight (seeds 201 et 203 : 5 locations du slot absentes du monde recalculé, voir BACKLOG ; seed 202 : go mode ok) ;
  Zuma Deluxe et Trombone Champ (la génération de test échoue, sans rapport avec l'app).
- **Retards de logique déjà connus ou sans avance** : Stardew Valley (retard d'un point, voir sa ligne), TerraNil
  (seed 201 : « River Valley » en retard à la sphère 19, voir BACKLOG). Leur go mode est correct.

## Ce qui manque pour la victoire (D41, campagne du 2026-11-14)

`validate_logic.py --goal-needs` vérifie à chaque sphère où la victoire est hors logique l'ensemble d'items donné
par l'app contre le multiworld complet : il suffit, chaque exemplaire est nécessaire, chaque « ou » remplace son
item, et « none » (même tous les items à venir ne suffisent pas) est vrai. Campagne : une seed aux options
aléatoires (`--first-run 901`) pour chacun des 99 jeux de la room avec logique (Factorio en `--lower-bound`).

- **OK du premier coup** : 89 jeux (calcul ≤ 2,5 s, souvent moins de 0,1 s).
- **Corrigés puis revalidés** : The Witness (panneaux de la chasse relus dans le `slot_data`, 3/3), Powerwash
  Simulator (but relu dans le `slot_data`, 4/4, go mode compris), ULTRAKILL (yaml + `slot_data`, 3/3 ; logique
  toujours OK sans yaml), Phantom Hourglass (métaux de boss : seed 903 et 2/2 avec le yaml de Romain ; seeds 901 et
  902 : génération de test en échec, sans rapport avec l'app), Cookie Clicker, AEMinecraft, KH Birth by Sleep.
- **Ensemble suffisant mais pas toujours minimal** (logique en retard ou minorée, jamais en avance) : Stardew
  Valley, Factorio.
- **Pas d'items manquants** (pool du monde impossible à reconstruire sans spoiler) : Lego Star Wars: The Complete
  Saga, Spirit Tracks (voir BACKLOG), Plants vs. Zombies (aucun item créé sous UT).
- **Génération de test en échec** (sans rapport avec l'app) : Big Walk, Zuma Deluxe.
