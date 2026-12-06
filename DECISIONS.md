# Décisions

Chaque choix non trivial, avec sa raison et les alternatives écartées.

## D1 — Exposition de l'app : bind sur 0.0.0.0:42753 (M0)
- **Constat :** Tailscale n'est pas installé sur le Pi (`tailscale` introuvable, pas d'interface `tailscale0`).
  Enigmatik n'a pas de déploiement en place : le back tourne via `docker compose` (nginx sur `APP_PORT`, 8080 par défaut),
  le front en `next dev -H 0.0.0.0`. Apache écoute sur `*:80` (vhost par défaut, sans rapport avec Enigmatik).
- **Choix :** même approche qu'Enigmatik-front : uvicorn écoute sur `0.0.0.0:42753`. Accessible en LAN, et via Tailscale
  dès qu'il sera installé (l'IP Tailscale du Pi sera couverte par `0.0.0.0`). Un `tailscale serve` éventuel est documenté
  dans `PROGRESS.md` (« À faire par Romain »).
- **Écarté :** reverse proxy Apache (demanderait `sudo`), bind sur l'IP Tailscale (inexistante).

## D2 — Universal Tracker : Tracker_v0.3.0, piloté comme bibliothèque (M1)
- **Choix :** `tracker.apworld` de la release **Tracker_v0.3.0** (FarisTheAncient/Archipelago), dernière release dont le
  core est AP 0.6.7 (v0.3.1+ visent 0.6.8). Installé dans `custom_worlds/` par `fetch_apworlds.py`.
- **Headless :** `worlds/tracker/TrackerCore.py` ne dépend pas de kivy (kivy n'est importé que dans les fonctions GUI de
  `TrackerClient.py`). On pilote `TrackerCore` directement (régénération mono-joueur `run_generator`/`TMain`, puis
  `updateTracker` = sweep `CollectionState`), sans lancer le client UT.
- **Licence :** MIT (fichier `LICENSE` racine du fork, hérité d'Archipelago ; pas de LICENSE propre à `worlds/tracker/`).
  On ne copie pas son code : on télécharge l'apworld et on l'importe. Attribution dans le README.
- **Écarté :** réimplémenter la régénération (plus de code, moins de compatibilité avec les hooks UT des apworlds :
  `interpret_slot_data`, `ut_can_gen_without_yaml`, `re_gen_passthrough`).

## D3 — Dépendances Python sur ARM (M1)
- `kivy`, `kivymd` (GUI) : non installés. `Pymem` (Windows) et `PyMemoryEditor` : installés (purs Python, importés par
  KH2 / Jak au chargement, inutilisés).
- `dolphin-memory-engine` ne compile pas sur aarch64 (sdist cassé, CMake introuvable dans l'environnement de build) et
  n'est utile qu'aux clients de jeu Dolphin. PokePark l'importe au chargement du monde : **stub** dans
  `backend/ap_stubs/dolphin_memory_engine.py`, mis en tête du `PYTHONPATH` de nos processus uniquement.
- `SKIP_REQUIREMENTS_UPDATE=1` pour empêcher `ModuleUpdate` d'AP d'essayer d'installer kivy.

## D4 — Génération de test « hébergeable » sans ROM (M2)
- `Generate.py --skip_output` saute **aussi** l'écriture du multidata (`.archipelago`) : impossible d'héberger la seed.
- **Choix :** `scripts/testenv/generate.py` remplace `World.generate_output` (l'étape qui patche les ROM / écrit les
  fichiers de jeu) par un no-op pour tous les mondes, puis lance la génération normale : on obtient le multidata et le
  spoiler sans jamais toucher de ROM. `--skip-output` reste disponible (étude de compatibilité).
- Le spoiler et le multidata ne servent qu'au code de test (`tests/`, `scripts/testenv/`).

## D5 — Format de `config/apworlds.yaml` (M1)
- Une entrée par jeu : `game` (nom exact du monde), `source` (`core`|`github`), `repo`, `tag` (`latest` ou épinglé),
  `asset` (glob), `allow_prerelease`. Section `tools` pour Universal Tracker. Le lock garde tag, URL, sha256.
- `fetch_apworlds.py` réutilise la version verrouillée tant qu'on ne passe pas `--update` (reproductible).
- Le nom de jeu de Super Mario Odyssey est **« Spicy Meatball Overdrive »** dans l'apworld v1.5.3 : c'est ce nom qui
  sert de clé (il apparaît tel quel dans le datapackage du serveur).

## D6 — Sweep maison plutôt que `TrackerCore.updateTracker` (M5)
- UT crée chaque item reçu avec `create_item` (classification par défaut) et n'applique les flags du serveur qu'en OU.
  Les items que la génération a rétrogradés (ex. fraises Celeste excédentaires, cellules de Jak) comptaient donc
  comme progression → logique surestimée (détecté par la comparaison de référence).
- **Choix :** on garde UT pour la **régénération** du monde (yaml / `slot_data` / hooks UT) et on fait le sweep
  nous-mêmes (`SlotLogic.in_logic`) avec la classification **exacte** issue de `NetworkItem.flags`.
  Exception : l'inventaire de départ (location −2) et les items serveur (−1) sont envoyés avec `flags = 0` par
  MultiServer → on garde la classification du monde (comme UT).
- La logique « glitched » d'UT n'est pas exposée (pas demandée).

## D7 — Adaptateurs de régénération par jeu (M5)
- Certains mondes font des tirages aléatoires qui changent la logique sans implémenter les hooks UT. Quand le résultat
  est connu d'un tracker classique, un adaptateur (`backend/multitracker/logic/adapters.py`) le rejoue pendant la
  régénération (patch de classe actif uniquement pendant la régénération du slot, dans le process worker).
- **TWW HD** : entrées = `slot_data["entrances"]` ; donjons requis (mode required bosses) déduits de la liste des
  locations du slot (cochées + manquantes, envoyée par le serveur au Connect) : les locations des donjons bannis
  n'existent pas. Aucune donnée de spoiler.
- **Inventaire de départ** (2026-10-11) : un adaptateur peut aussi recevoir les items reçus de la location −2
  (`START_ADAPTERS`, ex. lune de départ de Lethal Company), connus de tout client du slot. La clé de cache du monde
  régénéré les inclut pour ces jeux seulement.
- **Items reçus** (2026-10-11) : un crochet par jeu (`RECEIVED_HOOKS`) corrige les items reçus, recréés depuis leur
  nom, avant le sweep, quand le monde leur attache un état à la création (Stardew : compteur d'items de
  progression selon la classification avant remplissage). En cas d'ambiguïté, la valeur la plus prudente.

## D8 — Options aléatoires dans les yamls du joueur (M5)
- Une option `random`/pondérée serait re-tirée différemment par la régénération. Si le monde met l'option sous le
  même nom dans `slot_data`, on injecte la vraie valeur ; sinon la logique reste calculée mais un avertissement
  s'affiche sous le badge (« logique peut-être approximative »).

## D9 — Activation de la logique par jeu (M5)
- `logic: true` dans `config/apworlds.yaml` seulement pour les jeux validés (référence + bout en bout + campagne
  d'options aléatoires). Les autres affichent « Logique indisponible » (niveau 1 seulement), modifiable à la main.

## D10 — Un seul process worker pour la logique (M5)
- La génération AP n'est pas thread-safe et garde de l'état global : un process `spawn` dédié, requêtes sérialisées,
  redémarré s'il meurt ou dépasse 300 s. Un monde régénéré est gardé en mémoire par slot (clé : jeu, slot,
  `slot_data`, contenu du yaml). Sur la seed de test : ~8 s pour le premier calcul (import des mondes), puis < 0,1 s.

## D11 — « Actif » = check récent, pas le statut client (2026-10-11)
Le tri demandé par Romain met les jeux « connectés » d'abord. Le statut client du serveur ne le dit pas de façon
fiable : la connexion de l'app (tag Tracker) fait passer le slot à CLIENT_CONNECTED, et tant qu'elle reste ouverte
le serveur ne remet pas le statut à CLIENT_UNKNOWN quand le jeu se déconnecte. Un slot est donc « actif » s'il a fait
un check dans les 30 dernières minutes (horodatage vu par l'app, persisté). « Le plus de checks » = le plus de checks
en logique (ce qu'il y a à faire tout de suite), puis le plus de checks restants.
Limites acceptées (relecture M12) : une mise à jour de plus de 10 checks d'un coup (`!release`, `!collect`, but d'un
autre jeu) n'est pas de l'activité ; un `!collect` plus petit d'un autre joueur, si. Depuis D29, des checks qui
arrivent au même moment dans plusieurs slots suivis ne sont pas de l'activité non plus. L'heure affichée est celle du
serveur : le navigateur corrige son horloge avec `now` de `/api/slots`.

## D12 — Logique d'autres jeux seulement à version identique (2026-10-11)
Pour un apworld non core, la logique n'est activée que si le checksum du datapackage du jeu dans la room est
identique à celui de l'apworld installé : sinon la logique pourrait venir d'une autre version que celle de la
génération et mentir.
Appliqué partout depuis le 2026-10-11 (pas seulement aux autres jeux) : le worker de logique compare le checksum du
jeu envoyé par la room (RoomInfo) à celui de l'apworld installé et répond « logique indisponible » s'ils diffèrent.
L'inventaire `scripts/room_inventory.py` (→ `docs/COMPAT-room.md`) a montré que la room de Romain utilisait TWW HD
`main` (commit c2188264, pas la release v1.0.2-beta) et AEMinecraft 0.7.0-rc : `config/apworlds.yaml` les épingle
(`commit:` pour une branche, nouvelle source de `scripts/fetch_apworlds.py`).

## D13 — shadcn-vue + Tailwind CSS 4 pour l'interface (2026-10-11, demandé par Romain)
Composants shadcn-vue (style new-york) copiés dans `frontend/src/components/ui/` (modifiables : variantes de badge
`good`/`warn`/`info`/`muted`, `Card` avec prop `as`), sur reka-ui, Tailwind CSS 4 via `@tailwindcss/vite`, icônes
lucide. Versions figées dans `package.json`, tout en local (`node_modules/`). Les couleurs restent celles de l'app,
exposées en variables shadcn (`--background`, `--primary`…) et reliées au thème existant : la variante `dark:` suit
`data-theme="dark"`, ou le système quand le choix est « Auto » (`@custom-variant dark` dans `style.css`), donc pas de
classe `.dark` à gérer en JS. Coût : JS 92 → 221 Ko (77 Ko gzip), acceptable sur le réseau local.
Ajouter un composant : `cd frontend && npx shadcn-vue@2.8.2 add <nom>`.

## D14 — Vérification de la vraie room laissée à Romain (2026-10-11)
La room de Romain dort depuis le branchement (22 slots déconnectés, `room_sleeping`). La consigne interdit de la
réveiller pour un test : les deux tâches M11 restantes (vérification sur la room éveillée, relecture finale) sont
marquées `[!]` « à vérifier par Romain » ; la marche à suivre est dans PROGRESS.md (« À faire par Romain »).

## D15 — e2e : un tour sans progrès est rejoué une fois (2026-10-11)
Un lancement sur six de `m14b` a échoué alors que la logique recalculée hors app sur l'état bloqué était juste et que
le worker, avec tous les mondes du lot dans un même process, donnait aussi le bon résultat : course dans la boucle
du test (message du serveur arrivé tard). `play_until_done` attend 2 s et refait un tour avant de déclarer le slot
bloqué : une vraie sous-estimation reste bloquée au tour suivant et fait toujours échouer le test. Le nombre de
tours rejoués est écrit dans le résultat (`retries`).

## D16 — Journal en direct dans l'interface (2026-10-11, demandé par Romain)
La page « Journal » lit le fichier `data/logs/app.log` plutôt qu'un handler de logging : il contient tout (app,
worker de logique, sorties d'Archipelago et d'uvicorn), comme `scripts/app.sh logs`. Lecture seule, accessible comme
le reste de l'app (réseau local / Tailscale) ; rien de secret n'y est écrit et le mot de passe de la room est masqué
par sécurité. Le flux se ferme au bout de 30 min pour qu'aucune connexion ne survive à un arrêt de l'app.
Les ≈ 430 lignes d'erreurs sans gravité écrites par Archipelago à chaque démarrage du worker (mondes core dont les
dépendances ne sont pas installées, apworlds sans manifeste AP 0.7) sont résumées en une ligne : sinon le filtre
« Erreurs » ne montrait que ça. Les autres messages passent tels quels.

## D17 — Tableau de bord : fil des items reçus et tri au choix (2026-10-11, demandé par Romain)
Le fil « Derniers items reçus » ne montre que les items envoyés par un autre joueur (ou le serveur) dont l'heure de
réception est connue : ni les items trouvés dans son propre monde (on vient de les ramasser soi-même), ni
l'inventaire de départ, ni les items reçus avant que l'app suive le slot. Le serveur garde les 20 derniers par slot
(`/api/items/recent`), pour qu'un filtre sur un joueur ait toujours sa part ; le front filtre et en montre 5 (ou 30).
Il est rechargé (regroupé sur 1 s) quand le nombre d'items reçus ou de nouveaux items d'un slot change.
Tri « % en logique » : checks en logique / total du jeu (le même rapport que la partie bleue de la barre), choix de
Romain. Dans les tris « En logique » et « % en logique », les jeux sans logique puis les jeux terminés vont à la fin
et les égalités gardent l'ordre « Conseillé ». Les jeux terminés ne comptent pas dans le total « en logique ».
Sur mobile (< 700 px), l'en-tête n'est plus collé en haut : avec les totaux et le tri, il prenait près de la moitié
de l'écran.
Jeu actif en grand panneau (demande de Romain) : tout jeu « actif » (réglage « Actif » de la page Configuration,
30 min par défaut) passe en tête dans une carte pleine largeur, détails affichés d'emploi (locations en logique,
nouveaux items, hints) et rafraîchis en direct. « Masquer les détails » reste respecté. Le fil des items reçus reste
au-dessus (bandeau du haut demandé avant), réduit à 3 items sur téléphone pour garder le jeu actif visible.

## D18 — Objectifs : un descripteur par jeu, slot_data d'abord (2026-10-12, demandé par Romain)
Les options d'objectif viennent du slot_data quand le monde les y met (c'est ce que le générateur a vraiment utilisé :
sur la vraie room, Jak and Daxter a 20/45/72 cellules et KH2 35 Lucky Emblems, alors que les yamls du dossier disent
25/50/80 et 40), sinon du yaml du joueur (valeurs aléatoires ignorées). L'avancement ne vient que de ce qu'un tracker
voit : items reçus (Lucky Emblems, Power Stars, badges…), locations cochées (boss de donjon, arbres d'Ori, decks
gagnés à Balatro…). Les étapes qui sont des événements du jeu sans location (boss final de SM64, récompenses de
donjon d'OoT, victoires de Slay the Spire) sont marquées « invisibles » ; la dernière étape, le but lui-même, vient
du statut envoyé par le serveur. Le % de la page est une estimation (moyenne des compteurs et des étapes visibles).
Un jeu sans descripteur affiche seulement « But atteint » ou non.

## D19 — Yaml d'une autre room : Celeste suit le slot_data, et l'app le signale pour les autres jeux (2026-10-13)
Romain a changé de room sans changer ses yamls (`config/players/romain/`). Les jeux régénérés depuis le yaml prenaient
donc les options de l'ancienne room ; pour Celeste (roomsanity activé dans la nouvelle), les ~680 locations de salles
manquaient au monde recalculé et la logique affichait 2 checks. Deux changements :
- **Celeste** : un adaptateur applique les options de logique que `fill_slot_data` copie telles quelles, la zone du
  but (envoyée par niveau, « 9a ») et le nombre de fraises requises (calculé dans `create_items`). Validé 9/9 avec
  l'ancien yaml contre des seeds aux bonnes options, et 6/6 sans régression avec le yaml de la seed.
- **Tous les jeux** : si le serveur annonce des locations du slot que le monde recalculé n'a pas, la carte le dit
  (« N locations du slot manquent au monde recalculé… »). Aucune fausse alerte sur les 66 slots des seeds de test.
  Sur la vraie room au 2026-10-13 : SM64, Odyssey, Ori WotW, TWW HD et AEMinecraft ont des yamls d'une autre room.
Pas de « slot_data prioritaire » générique : un nom d'option peut avoir un autre sens dans le slot_data (Ori WotW,
`bonus`, différent du yaml sur une seed pourtant cohérente). La vraie solution reste d'importer les yamls de la room.

## D20 — Historique : heure et contenu des checks faits (2026-10-14, demandé par Romain)
- **Heure d'un check** : celle où l'app le voit fait (le serveur ne date rien), mêmes règles que les items (D11) :
  inconnue pour les checks faits avant que l'app note les heures, intervalle pour ceux faits pendant une absence.
- **Contenu d'un check fait** : demandé au serveur avec `LocationScouts`, autorisé par Romain avec possibilité de le
  couper (option « Demander au serveur le contenu des checks déjà faits », `scout_checked`, activée par défaut).
  Pas de spoiler : seulement des locations **déjà faites** (l'item est déjà parti), et `create_as_hint: 0` (rien
  n'est créé ni montré aux autres joueurs). Le garde-fou est dans `SlotTracker._send` : toute autre forme est refusée.
  Le résultat est gardé en base (`check_log`) : une location n'est demandée qu'une fois. Sans l'option, le contenu
  vient des items reçus par les slots suivis (ce qui part chez un joueur non suivi reste inconnu).
- **Jeu actif choisi à la main** (sur l'appareil, `localStorage`) : « Définir comme actif » épingle un jeu ; les autres
  ne restent actifs que s'ils ont un check plus récent que ce choix. « Plus actif » retire un jeu jusqu'à son prochain
  check. En mode compact, un clic dans la liste épingle le jeu : une seule notion de « jeu actif ».
- **Mode compact** : la carte du jeu actif (choisi, sinon le check le plus récent, sinon le premier de la liste) à
  gauche, la liste de tous les jeux à droite (nom, barre, en logique, restants).
- Fond étoilé et thèmes : après les maquettes de Claude Design (`docs/design/BRIEF-claude-design.md`).

## D21 — v2 « Observatoire » servie à côté de la v1 sous /v2 (2026-10-15, demandé par Romain)
v2 servie à côté de la v1 sous `/v2` : un seul point d'entrée qui charge l'une ou l'autre (code et CSS séparés), mêmes store et API, préférences `amt-v2-*` séparées, choix du jeu actif partagé. Thèmes définis en TS (`src/v2/lib/tokens.ts`) et appliqués en variables CSS pour tester le contraste.

## D22 — Tableau de bord de la room complète (2026-10-23, demandé par Romain)
Une seule connexion d'écoute en plus, sur un des slots configurés (tags `Tracker`, `items_handling` 0, liste blanche
`LISTENER_COMMANDS` : GetDataPackage, Connect, Get, SetNotify) : le serveur envoie à chaque client de l'équipe les
ItemSend, Join/Part et statuts de toute la room. Il ne rejoue jamais les messages manqués : après une coupure, les
checks sont rattrapés depuis l'API du site (`/api/tracker/<id>`, `player_items_received`, sans heure), avec une
fenêtre « entre … et … » (début de la coupure ou dernier `last_live_at` enregistré). Stockage en ajout seul :
`data/room_feed/<seed>/checks-AAAA-MM-JJ.jsonl`, `presence.jsonl`, `state.json` (nettoyage plus tard). Joueurs :
regroupement automatique par les 3 premières lettres du nom de slot, corrections dans `config/room_players.yaml`.
« En jeu » : client de jeu connecté (Join sans tag outil, statut 10/20 pour les slots que l'app ne suit pas) ou check
depuis moins de 10 min ; pour les slots suivis, le statut serveur est faussé par nos propres connexions. Les groupes
d'item links ne comptent pas comme joueurs. Désactivé par défaut (`room_dashboard`), activé pour Romain.

## D23 — Version portable pour Windows, sans WSL (2026-10-24, demandé par Romain)
Un zip à dézipper, construit par GitHub Actions sur une machine Windows (`.github/workflows/windows.yml`) : lancement à
la main (artifact du run) ou release GitHub sur un tag `v*`. Pas d'exe unique (PyInstaller) : Archipelago charge les
mondes et les apworlds depuis ses dossiers, et le moteur de logique lance des process Python (`spawn`).
- **Python** : CPython 3.13 autonome (python-build-standalone, installé par `uv`), déplaçable, dépendances installées
  dedans par pip. Pymem gardé (il marche sous Windows), kivy/kivymd retirés comme sur le Pi.
- **Multitracker.exe** : petit programme Go qui lance `python\python.exe scripts\windows\launcher.py` dans la même
  console. Le lanceur (Python, bibliothèque standard, testé sur le Pi) fait ce que fait `scripts/app.sh` au premier
  plan : `config/room.yaml` copié de l'exemple au premier lancement, journal dans `data/logs/app.log`, attente de
  `/api/health`, ouverture du navigateur ; fermer la fenêtre arrête l'app.
- **127.0.0.1 par défaut** (pas d'alerte du pare-feu Windows) ; `--host 0.0.0.0` pour le réseau local.
- **Rien de personnel dans le zip** : ni `config/room.yaml`, ni `config/players/*`, ni `data/`. Les données restent dans
  le dossier ; mise à jour = nouveau dossier + copie de `config/room.yaml`, `config/room_players.yaml`,
  `config/players/` et `data/` (dézipper par-dessus laisserait d'anciens apworlds).
- La construction vérifie que chaque apworld se charge sous Windows (`check_apworlds.py`) et démarre l'app
  (`Multitracker.exe --smoke`). L'exe n'est pas signé : SmartScreen avertit au premier lancement.

## D24 — v2 par défaut sur /, v1 sur /v1 (2026-10-24, demandé par Romain)
Romain arrive maintenant sur la v2 : `/` charge la v2, `/v1` la v1. L'ancienne adresse `/v2` charge la v2 puis
s'affiche comme `/` (`history.replaceState`, le hash est gardé), pour les favoris et les écrans d'accueil des
téléphones. Le serveur ne change pas (il renvoie `index.html` pour toute adresse inconnue) ; tout est dans
`src/main.ts` et `src/lib/v2path.ts`. Les préférences restent séparées (`amt-v2-*` pour la v2).

## D25 — Mises à jour depuis l'app (2026-10-24, demandé par Romain)
Page Configuration, bloc « Mises à jour » (« Vérifier maintenant », « Mettre à jour ») et bandeau dans les deux
interfaces ; vérification automatique une fois par jour (`backend/multitracker/updater.py`, `/api/update*`).
- **Horloge** (2026-11-10) : le jour se compte à l'heure réelle, veille comprise (`checked_at`, relu toutes les
  5 min) ; un `asyncio.sleep` de 24 h ne compte que le temps allumé, et un PC mis en veille la nuit ne vérifiait plus
  qu'au bout de plusieurs jours. Le bandeau redemande l'état toutes les 5 min et au retour sur l'onglet : le lanceur
  Windows ouvre la page avant la première vérification (une minute après le démarrage).
- **Version portable (Windows)** : suit les releases GitHub. L'app télécharge le zip, vérifie son sha256 (`digest` de
  l'API GitHub), l'extrait dans `update\new\` et s'arrête avec le code 75. `Multitracker.exe` (`update.go`) remplace
  alors chaque dossier du zip (l'ancien va dans `update\old\`), seulement les fichiers du zip dans `config\`, jamais
  `data\`, et relance ; si la nouvelle version ne répond pas (code 3 du lanceur), il remet l'ancienne. C'est l'exe qui
  échange les fichiers parce que `python.exe` est verrouillé tant qu'il tourne ; Windows laisse renommer un exe lancé.
  Le zip contient `VERSION` (tag, ou `git describe` pour un run manuel : `v0.1.0-3-gabc` est plus récent que `v0.1.0`).
  `Multitracker.exe --update` fait la même chose sans l'interface. Testé de bout en bout dans le workflow (une copie
  « v0.0.1 » du dossier se met à jour vers le zip construit).
- **Dépôt git (le Pi)** : suit `origin/main`, pas les releases (le Pi est aussi le poste de développement).
  `scripts/update.sh`, lancé détaché (`start_new_session`) pour survivre au redémarrage : `merge --ff-only
  --autostash`, réinstallation de ce qui a changé seulement, `npm run build`, `app.sh restart` si le backend a changé.
  Refus si commits locaux non poussés ou autre branche. Comparaison avec le commit sur lequel l'app a **démarré**
  (`MT_UPDATE_SINCE`), pas avec HEAD : les sessions de dev commitent dans le dépôt du Pi sans redémarrer l'app.
- État partagé dans `data/update/status.json` (écrit avant le redémarrage, lu après). POST refusés sans
  `Content-Type: application/json` (un autre site ne peut pas les déclencher depuis le navigateur). Pas d'option pour
  couper la vérification (un appel GitHub ou un `git fetch` par jour) ; tout appareil du réseau local qui ouvre l'app
  peut lancer une mise à jour, toujours depuis le dépôt de Romain.


## D26 — Jeux de la nouvelle room : apworlds et yamls fournis par Romain (2026-10-24)
Room `rsRyiqQFQWGRdqg3zHurYw` : 156 slots, 102 jeux, dont 55 sans apworld ici. Romain a fourni le dossier
`custom_worlds` de la génération (`worlds.zip`) et les yamls de tous les joueurs (`yamls.zip`), déposés dans
`incoming/` (gitignoré).
- **Apworlds** : la version de la room est celle du fichier du générateur. Pour chacun, on cherche une release GitHub
  dont le fichier a **le même sha256** (`digest` de l'API GitHub, index Eijebong/Archipelago-index) : 32 trouvés,
  ajoutés à `config/apworlds.yaml` (`source: github`, tag épinglé, sha256 dans le lock), sans logique tant que le jeu
  n'est pas validé. Les 20 autres n'ont pas de source publique identique : copiés à la main dans `custom_worlds` du Pi
  pour la validation, en attendant de décider comment les distribuer (le zip Windows ne prend que le lock).
  Inventaire (`scripts/room_inventory.py`) : 99 jeux sur 102 ont le checksum de la room.
- **Yamls des autres joueurs** : `config/players/room/` (gitignoré, le repo est public) ; jamais dans les fixtures de
  test (yamls générés au hasard par `validate_logic.py`).
- **Archipelago reste en 0.6.7** : seuls TUNIC et Pokemon Emerald (mondes core modifiés en 0.6.8, un apworld ne peut
  pas remplacer un monde core) en dépendent ; ils attendaient un passage en 0.6.8 (réglé sans, voir D28). Musipelago_Mathcroft-Music
  (1 slot) : apworld absent.
- **Releases** : un lot de 5 jeux validés = une version `v0.2.N`.

## D27 — Apworlds sans source publique : importés depuis l'Archipelago de chaque joueur (2026-10-24)
Les 20 apworlds de la room sans release publique identique (D26) ne peuvent pas être mis dans le zip : le dépôt et les
releases sont publics et ce ne sont pas nos fichiers. Les joueurs utilisent la version Windows et ont tous Archipelago
installé avec ces apworlds (ils jouent dans la room) : option retenue par Romain, l'app les importe de là.
- `config/apworlds.yaml` : ces jeux ont `source: user` (rien à télécharger ni à vérifier en CI ; logique activée comme
  les autres, après validation).
- Page Configuration, panneau « Apworlds de ton Archipelago » : chemin prérempli (`%ProgramData%\Archipelago\custom_worlds`
  s'il existe), bouton « Importer ». Seuls les jeux `source: user` sont copiés dans `data/apworlds/` (gardé par les
  mises à jour) : un autre apworld n'apporterait pas de logique, et des outils (présence Discord, gestionnaire
  d'apworlds…) n'ont rien à faire tourner ici ; un jeu fourni par l'app garde la version validée. Le jeu est lu dans `archipelago.json` ou la ligne
  `game = "…"` de l'archive : l'import n'exécute rien.
- `apenv.setup()` recopie ces fichiers dans `vendor/Archipelago/custom_worlds/` une fois par process (worker de logique,
  génération, scripts), sans écraser un fichier de l'app ; une copie à jour est laissée en place (pas de trou pour un
  process concurrent). Liste des fichiers copiés : `custom_worlds/.user_apworlds.json`.
- Version : pas de contrôle à l'import ; le worker refuse la logique si le checksum diffère de la room (D12), et
  « Vérifier les versions » compare tout de suite les checksums (commande `checksums` du worker).
- Après un import, le worker de logique est redémarré (il ne charge les mondes qu'une fois) et tous les slots recalculés.


## D28 — Derniers jeux de la room : TUNIC 5.0.2 à la place du core, checksum d'Emerald (2026-10-26)
D26 laissait TUNIC et Pokemon Emerald « en attente d'Archipelago 0.6.8 ». Les deux se règlent sans changer de version
d'Archipelago :
- **TUNIC** : la room a l'apworld 5.0.2 (`silent-destroyer/tunic-randomizer`, même sha256 que le fichier du
  générateur ; c'est aussi le TUNIC du core 0.6.8). AP 0.6.7 charge d'abord son dossier `worlds/tunic` et ignore un
  apworld du même jeu. Nouvelle clé `replaces_core: true` dans `config/apworlds.yaml` : `apenv.setup()` installe un
  `MetaPathFinder` qui importe `worlds.<module>` depuis `custom_worlds/<filename>` au lieu du dossier du core
  (`vendor/` reste intact). Tout process qui charge AP passe par `apenv.setup()` (worker, génération, scripts ; les
  sondes de `room_inventory.py` et `check_apworlds.py` aussi). Le serveur de test garde le TUNIC du core : il prend
  noms et checksums dans la multidata.
- **Pokemon Emerald** : même version que la room (core 0.6.7), checksum différent seulement parce qu'Emerald construit
  ses régions dans l'ordre de `pkg_resources.resource_listdir` : alphabétique sous Windows (NTFS, là où la room a été
  générée), ordre de hachage sur ext4. Même contenu, autre ordre des clés, autre checksum (D12). `apenv.setup()` trie
  ce listing pour les dossiers (pas pour les apworlds zippés, déjà dans l'ordre de l'archive sous Windows).
- **Limite d'Emerald** : avec `wild_pokemon` aléatoire, l'espèce de chaque rencontre sauvage est tirée à la
  génération et ni le `slot_data` ni le serveur ne la donnent. « Pokedex - X » (événement `CATCH_X`) et le sceau des
  Regi (Wailord + Relicanth) ne sont jamais comptés en logique : retard possible, jamais d'avance (adaptateur
  `_pokemon_emerald`). Le reste du slot est exact.
- Restent sans logique : Musipelago_Mathcroft-Music (apworld absent des fichiers de la room), Factorio (slot_data vide),
  Archipelago (pas un jeu), OoT (mis de côté).

## D29 — Configuration : garder la sélection, ne reconnecter que ce qui change ; collects pas actifs (2026-10-26, demandé par Romain)
- **Sélection des slots** : à l'ouverture de la page Configuration, la découverte de la room cochait tout nouveau slot
  qui a exactement un yaml correspondant. Avec les yamls de toute la room dans `config/players/room/`, tous les slots
  se retrouvaient cochés. Ce pré-cochage n'a plus lieu qu'à la première configuration (aucun slot enregistré) ; ensuite
  on retrouve exactement les slots enregistrés (les autres reçoivent quand même leur yaml, prêt si on les coche).
- **Rechargement** : `Service.reload` arrêtait et relançait toutes les connexions à chaque enregistrement. Il compare
  maintenant l'ancienne et la nouvelle config : serveur, room, mot de passe ou `scout_checked` différents → tout se
  reconnecte (comme avant) ; sinon seuls les slots retirés, ajoutés ou qui changent de jeu se (dé)connectent, un autre
  yaml relance seulement la logique, et l'écouteur de la room complète ne redémarre que si son option ou la liste des
  slots change. `wake_room` et les propriétaires ne reconnectent rien.
- **Activité et collects** : quand un joueur finit, le serveur coche d'un coup, dans tous les mondes, les locations
  qui contiennent ses items (collect ; le serveur lui-même ne compte pas ça comme de l'activité). Chaque monde n'en
  reçoit souvent que quelques-uns, sous le seuil de 10 de D11 : tous les jeux devenaient actifs. Les trackers ont le
  tag `NoText` (pas de messages « X has collected… » : ils recevraient aussi tout le texte de la room), donc la règle
  est temporelle : des checks dans plusieurs slots suivis à moins de 2 s d'intervalle sont un collect/release, et
  l'activité déjà notée pour les premiers est reprise. Limites acceptées : un collect qui ne touche qu'un seul slot
  suivi le rend encore actif ; deux joueurs suivis par la même app qui font un check dans la même seconde perdent
  ce check comme activité (le suivant compte).

## D30 — Page « Indices » : accessibilité chez les autres joueurs et ce qui bloque (2026-10-27, demandé par Romain)
- **Quels hints** : ceux que les trackers des slots suivis reçoivent déjà (`_read_hints_<team>_<slot>`), qui
  contiennent les hints où le slot trouve un item et ceux où il le reçoit, autres joueurs compris. Une location hintée
  vue par deux slots suivis n'est affichée qu'une fois (`slots` liste les deux, pour le filtre par joueur).
- **Accessibilité chez un autre joueur** : il faut sa logique, donc ses checks et ses items reçus. Le multitracker
  ouvre pour cela une connexion tracker en lecture seule (mêmes tags `Tracker`/`NoText`, même liste blanche) au slot de
  celui qui doit trouver un item d'un slot suivi, si le hint n'est pas trouvé. Pas de mot de passe de slot en plus :
  celui de la room suffit, comme pour les slots suivis. Coût mémoire : un monde régénéré par slot dans le worker de
  logique, d'où un maximum de 12 slots (ceux qui ont le plus de hints), un recalcul au plus toutes les 5 s, et
  l'option `hints_foreign_logic` pour tout couper. Le yaml du joueur est pris dans `config/players/` s'il existe (même
  nom et jeu), sinon `slot_data` seul (`validate_logic.py --no-yaml`). Quand plus aucun hint ne le demande, la connexion se ferme et le worker
  libère le monde (`forget`).
- **Ce qui bloque** : calculé dans le worker, seulement pour les locations hintées hors logique. Candidats : les items
  de progression du pool du monde régénéré (items du pool + items placés par le monde, moins les items reçus) ; ce sont
  les items du jeu, pas leur emplacement : rien ne vient du spoiler. D'abord un item seul (un sweep par candidat, toutes
  les locations d'un coup) ; sinon, si la location reste hors logique avec tous les items restants : « hors logique » ;
  sinon un ensemble minimal (on retire les items un par un, puis on réduit les nombres par dichotomie). Budget de 5 s,
  au-delà : « plusieurs items ». Résultats en cache tant que les items reçus ne changent pas. L'ensemble trouvé est
  *un* ensemble suffisant minimal, pas forcément le seul.
- **Rafraîchissement** : événement SSE `hints` (au plus un par seconde) ; la page refait `GET /api/hints`.

## D31 — Indices épinglés côté serveur (2026-10-27, demandé par Romain)
- **Où dans l'interface** : seulement la page Indices (Romain ne veut pas d'épingles dans le tableau de bord).
- **Stockage** : table `pins` de la base SQLite (`seed_name`, `slot_name`, `location`), et non `localStorage` : une épingle
  posée sur l'ordinateur se retrouve sur le téléphone. Événement SSE `pins` à chaque changement ; le front recharge
  `GET /api/pins` (et à chaque reconnexion).
- **Quoi** : un check = une location dans le monde d'un slot de la room, suivi ou non (page Indices : on peut épingler
  la location d'un autre joueur qui contient un de nos items). La seed est celle de la room en cours : une nouvelle
  room repart sans épingles, les anciennes restent en base.
- **Fin** : un check fait est désépinglé (à la réception des checks pour un slot suivi, à la lecture pour les autres
  slots connectés). Pour un slot qu'on ne suit pas du tout, l'épingle reste jusqu'à ce qu'on la retire.
- Pas d'épingle dans l'interface v1.

## D32 — Factorio : logique minorée (jamais en avance) et icône « Logique minorée » (2026-10-27, demandé par Romain)
- **Le problème** : le monde Factorio d'AP 0.6.7 n'a pas de `fill_slot_data`. Ce qui est tiré au hasard à la
  génération n'est écrit que dans le mod du jeu : packs de chaque recherche (`tech_cost_mix`), prérequis
  (`tech_tree_layout`), recettes des packs (`recipe_ingredients`), du silo, du satellite et de la pièce de fusée.
  Seul le choix des locations se retrouve, avec la liste des locations du slot.
- **Règles suffisantes** (`_factorio`, `adapters_m24.py`) : le tirage des locations rejoue celles du slot
  (`_SlotSample`) ; chaque recette tirée est remplacée par une recette qui contient tous les ingrédients possibles de
  son pool (et, pour un pack, toutes les machines possibles), d'où les technologies de progression recalculées ;
  chaque recherche `AP-N-…` exige l'automatisation de tous les packs jusqu'au palier N (le nom donne le pack le plus
  élevé ; dans toutes les formes d'arbre, les prérequis ont un palier inférieur ou égal). Ces règles impliquent les
  vraies : rien n'est en logique trop tôt. Exact quand l'arbre est `single` et le mix à 0 ou 100, sans recettes tirées.
- **Preuve par les checks** (`STATE_HOOKS`, appliqué après les items reçus, avant le sweep) : une recherche `AP-N-…`
  déjà faite prouve que le pack du palier N est automatisé ; le reste du palier apparaît alors en logique.
- **Mesure** (`validate_logic.py --lower-bound`, seul un « over » compte comme différence) : aucune location en
  avance sur 7 seeds. Exact (100 %) sur les 2 seeds sans recettes tirées ; 35 à 50 % des locations en logique
  trouvées avec recettes tirées ; 22 à 31 % avec le yaml de la room (`recipe_ingredients: science_pack`). La mesure
  par sphère coche tout un palier d'un coup : elle ne voit pas le gain de la preuve par les checks, qui compte en
  vraie partie.
- **Choix de Romain** : activer quand même (ce qui est affiché est sûr), en le disant dans l'interface.
- **Icône** : `logic.note` (API) porte une explication quand la logique d'un slot est minorée en connaissance de
  cause (`LOGIC_NOTES`, `adapters.py`) : Factorio sauf cas exact, Pokemon Emerald avec `wild_pokemon` aléatoire
  (« Pokedex - … » jamais en logique). Le front affiche un sablier à côté du nombre de checks en logique, avec un
  tooltip (survol, focus, ou appui sur mobile) ; dans la liste Focus (lignes-boutons), un simple `title`.


## D33 — Super Mario Odyssey : toutes les lunes reçues comptent pour quitter un royaume (2026-11-05, demandé par Romain)
- **Le problème** : après `create_items`, le monde (`meatballs.apworld`, `_demote_surplus_kingdom_moons`) passe de
  progression à useful toutes les lunes d'un royaume au-delà de son seuil de sortie (`KINGDOM_MOON_GATES` : Sand 16,
  Lake 8…), et le serveur les envoie comme useful. L'app reprenant la classification exacte du serveur, elle ne
  comptait que les copies restées progression. Sur la vraie room, Romain avait 13 Sand Kingdom Power Moon et une
  Multi-Moon (16 dans le jeu, Lake ouvert) dont seulement 4 + 1 progression : aucun check de Lake en logique.
- **Le jeu compte toutes les lunes** d'un royaume pour en sortir, et la règle `KingdomMoons` se calcule sur le pool
  entier. Crochet `RECEIVED_HOOKS` (`_smo_received`, `adapters.py`) : les lunes reçues des royaumes à seuil
  redeviennent progression. Rien n'est inventé : seulement des items déjà reçus.
- **Validation** : la référence (`tests/logic_reference.py`) suit le jeu de la même façon (copie progression des
  lunes rétrogradées) ; sans cela, toute différence serait un « over » attendu.
- **Mesure** : `validate_logic.py "Spicy Meatball Overdrive" --runs 3` : 2 OK, 1 NC (génération non reproductible) ; bout en bout `m7b` OK.
- **Effet sur la room** (2026-11-05) : 38 → 114 checks en logique (Lake 18, Wooded 44, Lost 14 en plus).


## D34 — Go mode, but de Fall Guys, but choisi à la main (2026-11-07, demandé par Romain)
Conception : `docs/superpowers/specs/2026-11-07-go-mode-et-but-manuel-design.md`.
- **Fall Guys** : un joueur de la room ne voyait pas ses Final Round Tickets. Aucun descripteur d'objectif : la carte
  disait « But non décrit ». Descripteur `fall_guys` (`goals.py`) : `final_round_tickets_required` (slot_data, puis
  yaml), puis « Win a Final Round » (le client ne l'envoie qu'avec assez de tickets).
- **Go mode** = la victoire est en logique avec les items reçus (et le but pas encore atteint). Le worker évalue la
  condition de victoire du monde (`multiworld.completion_condition`) sur l'état déjà balayé pour la logique. Le
  `lambda state: True` posé par défaut par `MultiWorld` ne compte pas (`has_real_completion`) : pour les mondes dont
  le client annonce lui-même la victoire, une location de but (`GOAL_LOCATIONS`, Fall Guys : « Win a Final Round ») ;
  sinon `goal_in_logic` vaut `null` et il n'y a pas de go mode. Un jeu peut être exclu par `go_mode: false` dans
  `config/apworlds.yaml`. Un jeu en go mode sans check en logique n'est pas BK.
- **Validation** : la référence (`tests/logic_reference.py`) évalue la même chose sur le multiworld complet à chaque
  sphère ; un go mode trop tôt est une erreur de `validate_logic.py` (« go mode » dans sa sortie), un go mode en
  retard est signalé. `tests/test_go_mode.py` : multi5 (5 jeux) et Fall Guys avec le yaml de natazox (30 tickets
  sur 50, qualifysanity 1000).
- **Affichage** : arc-en-ciel avec les trois couches de l'or (bord, filet intérieur, halo qui respire), fait des
  accents du thème (`go-1`…`go-7`, chacun lisible sur la carte) ; pastille « GO MODE », barres du but, compteur dans
  le bandeau. Or > arc-en-ciel > rouge. Figé avec `prefers-reduced-motion`.
- **But choisi à la main** : réglage `goal_override` (désactivé par défaut) ; par slot `goal: {option: valeur}`. Les
  conditions possibles sont les options `Choice` de l'apworld dont le nom évoque le but (`goal`, `victory`,
  `completion`, `win_con`, `ending`, sauf `location`/`method`), listées par le worker (`goal_options`). La valeur
  passe avant `slot_data` et yaml dans les descripteurs (source « manuel » ; objectif générique pour un jeu sans
  descripteur) et va dans le yaml dont le monde est régénéré (logique et go mode la suivent ; si le `slot_data`
  fixe déjà l'option, il garde le dernier mot pour la logique). Valeur hors des choix : refusée par l'API, ignorée
  à l'exécution. Quand le but reste inconnu, la carte garde son affichage et dit où le choisir si c'est possible.
  2026-11-11 (demandé par Romain) : le choix se fait aussi depuis l'onglet « But » d'un jeu et les cartes de la page
  Objectifs, seulement quand la case est cochée dans la Configuration (le résumé du slot porte alors
  `goal_options`/`goal_chosen`) ; `PUT /api/slots/<slot>/goal` écrit `config/room.yaml` comme la Configuration.
  Les conditions de victoire sont gardées sur disque (`data/cache/goal_options.json`, empreinte des apworlds) et
  la page Configuration ne les demande au worker que pour les jeux suivis, sans l'attendre : il importe tous les
  mondes (20 à 30 s sur le Pi) et passe d'abord la logique des slots (la page mettait 24 s à s'afficher).
- **Campagne** (100 jeux, `docs/COMPAT.md` § Go mode) : aucune avance restante. Terraria Beta : la référence
  suit maintenant la condition que l'apworld pose lui-même sous UT (locations de but atteignables), car sa victoire
  est un item à adresse, vu par le multiworld complet seulement après le boss. ArchipelaCode : `go_mode: false`
  (victoire = nombre de locations collectées dans l'état, sans rapport avec les problèmes résolus). La campagne a
  aussi trouvé un vrai bug de logique dans Emerald, sans lien avec le go mode : la ville de vol gratuit était tirée
  à nouveau au lieu d'être relue dans `slot_data.free_fly_location_id` (checks en avance) ; et les entrées de la
  Terra/Marine Cave, introuvables sans spoiler, restent fermées (Groudon et Kyogre jamais en logique : retard).
- **Pas fait** : test sur le vrai slot de natazox (la connexion d'une seconde instance à la vraie room a été refusée
  par les permissions de la session) ; go mode pour les slots non suivis (tableau de la room, Indices).


## D35 — Jak and Daxter : toutes les Power Cells reçues comptent (2026-11-07, demandé par Romain)
- **Le problème** : le monde ne crée en progression que les Power Cells dont il a besoin (`total_prog_cells`) ; les
  autres sont filler et le serveur les envoie comme filler. La logique d'AP ne compte que les items de progression.
  Sur la vraie room, Romain avait 25 cellules, dont 3 filler, pour un Fire Canyon à 25 : la logique en voyait 22,
  Fire Canyon restait hors logique alors que le jeu l'ouvrait.
- **Le jeu compte toutes les cellules** pour ouvrir Fire Canyon, Mountain Pass et Lava Tube. Crochet
  `RECEIVED_HOOKS` (`_jak1_received`, `adapters.py`) : les Power Cells reçues filler redeviennent progression
  (`progression_skip_balancing`, comme les autres). Même raisonnement que D33, rien n'est inventé.
- **Validation** : la référence (`tests/logic_reference.py`, `_counted_by_the_game`) compte aussi toutes les cellules ;
  `validate_logic.py "Jak and Daxter: The Precursor Legacy" --runs 3` : 3 OK (go mode compris) ;
  `tests/test_logic_jak.py` (fixture `jak_cells`, seuils de la room) : 22 + 3 filler = 25 de progression.
- **Effet sur la room** (2026-11-07) : `romain_jak1` passe de 15 à 63 checks en logique (Misty Island seulement →
  Fire Canyon, Rock Village, Precursor Basin, Lost Precursor City, Boggy Swamp).

## D36 — Infos du tableau de bord au choix, par appareil (2026-11-09, demandé par Romain)
- **Le problème** : des amis de Romain, chacun sur sa propre instance, trouvent le tableau de bord v2 trop chargé.
- **Réglage par appareil** (`localStorage`, `amt-v2-display`), dans Configuration › Affichage : densité Essentiel /
  Standard / Complet, puis une case par info (11 infos), qui vaut partout (totaux, bandeau, cartes, tuiles, Focus).
  Pas de réglage serveur : chaque ami a son instance, et les autres réglages d'affichage sont déjà par appareil.
- **Complet par défaut** : l'affichage d'avant, au pixel près (instantanés `tests/v2/display-baseline.test.ts`).
- **Jamais masqués** : gros chiffre, nom du jeu, alertes (erreur de connexion, BK, logique approximative ou
  indisponible), couleurs d'état, boutons, onglets Détails.
- Spec : `docs/superpowers/specs/2026-11-09-dashboard-display-prefs-design.md`.

## D37 — Balatro : le but se compte comme le mod, depuis son profil (2026-11-11, signalé par Romain)
- Constat (`balatrom`) : 7 checks « Ante 8 Green Stake » mais pas de but. Le mod (BurndiL/BalatroAP) ne regarde pas
  les checks : à chaque partie gagnée, il compte les victoires de son profil (`deck_usage`), qu'il recopie dans la
  data storage du serveur (`balatro_deck_wins<slot>_<team>`) et qu'il remplace par cette copie à la connexion.
  La victoire Erratic Deck en Green Stake du 2026-11-06 (11 checks arrivés d'un coup, sans doute une partie hors
  ligne) n'y est pas : le mod en compte 6.
- Le tracker lit cette clé (`Get` + `SetNotify`, déjà dans la liste blanche ; `GAME_STORAGE_KEYS` dans
  `ap/tracker.py`) et compte comme le mod (`goals.balatro_mod_wins`) : buts 0 (decks gagnés, tout stake),
  3 (decks gagnés au stake demandé ou plus) et 5 (paires deck + stake). Les victoires y sont indexées par la
  position dans la liste des stakes du mod (`included_stakes` du slot_data, puis les autres).
- Une victoire cochée mais absente du profil est nommée dans la note de l'objectif. Sans copie sur le serveur : les
  checks, comme avant.
- Pas un spoiler : c'est la progression du joueur, écrite par son propre client.

## D38 — Objectifs des autres jeux de la room (2026-11-11, demandé par Romain)
- `backend/multitracker/goals_room.py` : un descripteur par jeu de la room joué par les amis de Romain (77 jeux,
  écrits du plus joué au moins joué), ajouté à `DESCRIBERS` ; mêmes règles que `goals.py` (slot_data, yaml, items
  reçus, checks, noms des locations du slot ; jamais de spoiler).
- Chacun suit la condition de victoire de l'apworld (`completion_condition` et les options qu'elle lit). Quand
  l'avancement n'est visible que du client (événements, panneaux de chasse de The Witness, niveaux terminés
  d'ULTRAKILL, image de Paint…), l'étape est affichée « invisible pour un tracker » (`done = None`) plutôt
  qu'estimée.
- Les compteurs s'arrêtent à leur cible (`cap`) : des checks en plus de ce que le but demande ne comptent pas.
- Tests : `tests/test_goals_room.py` (chaque jeu sans données, puis sur la dernière seed de validation quand elle
  existe, et des cas écrits à la main pour les jeux sans seed). Pas de descripteur pour Musipelago (aucun apworld
  chargé) ni pour le slot « Archipelago » (pas un jeu).

## D39 — L'app s'arrête même avec une page ouverte (2026-11-11, signalé par des amis de Romain)
- Constat : sous Windows, une mise à jour depuis l'app restait longtemps sur « Redémarrage de l'app… ». Le flux
  d'événements de la page (`/api/events`) ne se fermait jamais : à l'arrêt, uvicorn attendait la fin des connexions
  (« Waiting for connections to close ») sans limite, et Multitracker.exe n'installe la nouvelle version qu'une fois
  l'ancienne sortie. Reproduit sur le Pi (l'app ne s'arrêtait pas en 60 s, et sortait dès la fermeture du flux) ; sur
  le Pi, `app.sh stop` la tuait au bout de 10 s (`kill -9`, sans l'arrêt propre de l'app).
- Correctif : les flux (`/api/events`, `/api/logs/stream`) regardent chaque seconde si le serveur s'arrête
  (`app.state.server.should_exit`, `api.stopping`) et se terminent ; uvicorn a en plus un délai de grâce de 3 s
  (`timeout_graceful_shutdown`) pour toute autre requête. Arrêt mesuré : 0,3 s avec deux flux ouverts.
- C'est l'ancienne version qui s'arrête : la mise à jour vers la version qui corrige reste lente une dernière fois
  (recharger la page après le clic débloque l'arrêt). Test : `tests/test_shutdown.py`.

## D40 — Enregistrer la configuration n'attend jamais le worker de logique (2026-11-11, signalé par des amis de Romain)
- Constat : avec un but choisi à la main, `PUT /api/config` (et `PUT /api/slots/<slot>/goal`) vérifiait le but
  contre les conditions de victoire du jeu, demandées au worker de logique quand elles n'étaient pas en cache :
  il fallait attendre qu'il charge tous les mondes (19 s mesurées sur le Pi, instance de test, 22 slots), ou qu'il
  finisse un calcul lent (jusqu'à 5 min par slot). Le cache (D34) était perdu à chaque mise à jour Windows :
  l'empreinte utilisait la date des fichiers, que l'extraction renouvelle.
- Correctif : le but est vérifié contre les conditions déjà connues (mémoire ou disque), sans attendre ; un jeu
  dont elles ne sont pas encore connues est accepté (à l'usage, `goal_choice` et le worker écartent une valeur
  que le jeu n'offre pas). Empreinte du cache : contenu de `apworlds.yaml`, `apworlds.lock.yaml`, `Utils.py` et
  `ut_worker.py`, nom et taille des apworlds livrés, date seulement pour ceux importés par l'utilisateur.
  Enregistrement mesuré ensuite : 0,01 s, cache vide, juste après le démarrage.


## D41 — Ce qui manque pour la victoire (2026-11-14, demandé par Romain)
- Sous le but de chaque slot qui n'est pas en go mode : les items qui manquent pour que la victoire soit en logique,
  avec leurs quantités, les items qui peuvent en remplacer un (« ou »), et, pour ceux qui ont un hint pas encore
  trouvé, où ils sont et si le check est faisable (même accès que la page Indices). Sur les cartes : « fin : N items
  manquants ».
- Calcul dans le worker (`SlotLogic.goal_needs`, op `goal_needs`), après la logique du slot, seulement si la victoire
  est hors logique (`goal_in_logic` faux) et que le go mode du jeu est fiable (`go_mode` pas à false) : il ne retarde
  jamais la logique. Même test de victoire que le go mode (`victory_location`, sinon condition de victoire).
  Zéro spoiler : règles du monde, son pool d'items et les items reçus, comme la logique ; rien sur l'endroit des items.
- Méthode : on ajoute tous les items de progression pas encore reçus (la victoire doit devenir atteignable, sinon
  « none »), puis on retire ce qui ne sert pas, par moitiés puis par paquets plus petits (la plupart des items d'un
  pool ne servent pas : bien moins de passages de logique qu'un par item), puis on baisse les quantités (dichotomie).
  Deux passes en ordre inverse : on garde la moins chère, l'autre donne les alternatives ; un item seul est essayé
  contre tous les autres. Ensemble minimal (rien ne peut en être retiré), pas forcément le plus petit possible.
- Budget de 20 s par calcul (`GOAL_BUDGET`) : au-delà, « many » (trop long à détailler), ou alternatives
  incomplètes (`complete: false`). Résultat en cache tant que les items de progression reçus ne changent pas.
- Items du slot = pool du monde régénéré + items de départ que le monde se donne lui-même (`push_precollected`,
  enregistrés pendant la régénération : Universal Tracker les retire de `precollected_items`) : les mondes
  de départ de KH Birth by Sleep (tirés au hasard, donc pas les mêmes que ceux de la vraie seed) ou la première
  Progressive Sword de The Wind Waker HD sortent du pool. Items reçus retirés (`counted`) : ceux de progression,
  inventaire de départ compris, sauf les copies du `start_inventory` du yaml (ajoutées par le générateur en plus des
  items du monde) et les copies rétrogradées en filler (Celeste : les fraises en trop, flags du serveur). Sinon il
  manquait des items à venir et la victoire paraissait impossible (« none ») ou trop proche. Corrige aussi ce qui
  bloque un indice (page Indices, D30).
- Victoire posée, verrouillée, sur un vrai check du slot (KH Birth by Sleep : « Victory » sur le boss final ;
  Ratchet & Clank 3, Mario Kart Double Dash) : la condition de victoire ne devient vraie qu'une fois ce check fait,
  donc le go mode ne s'allumait jamais avant, et les items manquants se réduisaient à « Victory ». Détecté depuis
  le monde (`locked_victory_location` : un item verrouillé sur un vrai check qui suffit seul à la condition) ; le go
  mode est alors ce check en logique, comme `VICTORY_ITEMS` (Haste). Test : `test_go_mode.py` (KH BbS, lot m7a).
- Chaque essai part d'une copie de l'état dont les régions atteignables sont remises à zéro (`fresh_copy`) : AEMinecraft
  déclare ses conditions indirectes mais en oublie, donc la mise à jour incrémentale des régions d'un état copié
  laissait des entrées bloquées, et le résultat dépendait de l'ordre d'exploration (« none » à tort). Sert aussi aux
  essais de ce qui bloque un indice (D30).
- Pool compté par le nom que le datapackage donne à l'id de chaque item (celui des items reçus et des hints) : Cookie
  Clicker donne le même id à « Unlock Bank » et « Progressive Bank » (le datapackage garde le second), les exemplaires
  reçus n'étaient jamais retirés du pool.
- Le pool compte aussi les items que le monde garde pour son propre pré-remplissage (`get_pre_fill_items`) :
  Universal Tracker s'arrête après `generate_basic`, ils ne sont ni dans le pool ni placés. Phantom Hourglass y garde
  ses métaux de boss (les 6 sont nécessaires à la victoire avec les options de Romain : « none » à tort avant).
- Pas d'items manquants quand le monde régénéré n'a pas son pool : Lego Star Wars: The Complete Saga
  (`PARTIAL_UT_POOL` : sous Universal Tracker il ne crée qu'une partie de son pool, sans les personnages tirés au
  hasard par la vraie génération ni les minikits ; Spirit Tracks, dont le pool dépend de tirages et d'options absents
  du `slot_data` : ses items « … Tracks », ses lapins) et tout monde régénéré sans aucun item (`_pool_known` :
  Plants vs. Zombies saute `create_items` sous UT). Ce qui reste à venir y est inconnu sans spoiler (« none » à tort
  sinon). Avoir moins d'items que de locations n'en est pas un signe : Powerwash Simulator laisse l'essentiel de ses
  filler à son `pre_fill`.
- Powerwash Simulator (adaptateur) : `goal_type`, `levels_to_goal` et `amount_of_levels_to_goal` ne sont pas dans le
  `slot_data`, la régénération gardait le but par défaut (chasse aux « A Job Well Done ») ; le `slot_data` les
  distingue (niveaux et `goal_level_amount` > 0 pour un but de niveaux, ["None"] et -1 sinon). Corrige aussi le go
  mode (en retard depuis M29 : `goal_level_amount` gardé en tuple, `jobs_done` recalculé au lieu d'être relu).
- The Witness (adaptateur) : les panneaux de la chasse (panel hunt) sont tirés au hasard et envoyés dans le
  `slot_data` (`hunt_entities`) mais jamais relus : la régénération en chassait d'autres, la victoire tombait au
  mauvais nombre de panneaux résolus (ensemble « suffisant » qui ne l'était pas). Corrige aussi son go mode.
- ULTRAKILL : `unlock_type` (niveaux ou couches) décide quels items existent et n'est pas dans le `slot_data` :
  yaml du joueur + `slot_data` (`YAML_PLUS_SLOT_DATA`), et pas d'items manquants sans yaml (`POOL_NEEDS_YAML`).
- Les items d'essai passent par le même correctif que les items reçus (`adjust_received`, rang de chaque exemplaire
  après ceux déjà reçus : compteur d'items de progression de Stardew Valley), aussi pour ce qui bloque un indice.
- Logique minorée ou en retard (Factorio, D32 ; Stardew Valley) : l'ensemble suffit mais n'est pas toujours minimal
  (des items en trop), jamais l'inverse.
- Vérification : `validate_logic.py --goal-needs` compare chaque résultat au multiworld complet de la génération
  (l'ensemble suffit, chaque exemplaire est nécessaire, chaque « ou » remplace bien son item, « none » vrai) ;
  campagne sur les jeux de la room avec logique : `EXTRA_ARGS=--goal-needs SUMMARY=needs scripts/testenv/campaign.sh`.
  Tests : `tests/test_goal_needs.py`, `frontend/tests/v2/goals.test.ts`.
- Choisi par slot (case « fin » de « Slots à suivre » dans la Configuration, `goal_needs: false` dans
  `config/room.yaml`, demandé par Romain) : activé par défaut ; désactivé, rien n'est affiché ni demandé au worker
  (moins de calcul sur le Pi). Le changer ne reconnecte rien ; le réactiver relance la logique du slot, les items
  manquants suivent. La case n'apparaît que pour les jeux avec logique.

## D42 — Configuration en onglets (2026-11-24, demandé par Romain)
- **Le problème** : la page était devenue très longue ; avec 156 slots dans la room, les options se retrouvaient
  sous la liste et « tout n'est pas vraiment rangé ».
- **Choix de Romain** : piste A (onglets) parmi trois (onglets, menu latéral, page repliable), au style de la v2.
  Spec : `docs/superpowers/specs/2026-11-21-config-page-design.md`.
- **Onglets** : Slots (yamls, slots, but, « fin »), Room (lien, mot de passe, test, réveil), Fonctions (Historique,
  Indices, but à la main, room complète, chacune avec la page qu'elle change), Affichage (cet appareil, appliqué tout
  de suite), App (apworlds, mises à jour, restauration). Un point signale un onglet à voir. L'onglet ouvert est dans
  l'adresse (`#config/<onglet>`) ; à l'arrivée : Room en première installation ou avec `#config?room=`, sinon Slots ;
  « Voir » du bandeau de mise à jour ouvre App.
- **Slots** : pastilles Suivis / Toute la room / À corriger, recherche sur slot, jeu et joueur ; tableau sur PC
  (≥ 700 px), liste + panneau par slot sur mobile.
- **Enregistrer** : une barre flottante n'apparaît que si le corps `PUT /api/config` diffère de celui de la config
  enregistrée (une association automatique de yaml à l'ouverture compte : elle doit être enregistrée) ; « Annuler »
  remet la config enregistrée. Après l'enregistrement, retour au tableau de bord comme avant.
- Code : état dans `components/config/form.ts` (`useConfigForm`), un composant par onglet dans `components/config/`.
  Aucun changement backend.


## D43 — Checks validés par un collect ou un release (2026-11-25, signalé par Romain)
- Constat : un `!collect` (ou le collect automatique à la victoire) fait valider par le serveur, dans tous les mondes,
  les checks qui tiennent les items du joueur ; un release valide ceux du monde qui release. Pour le serveur ces checks
  sont faits, pas dans le jeu. Le but d'AEMinecraft compte les advancements obtenus dans le monde Minecraft (mod :
  `RootAdvancementService.completedGoalAdvancements`) : la page affichait 40 / 67 pour 12 faits en jeu.
- Les connexions de suivi des slots ont le tag `NoText` : elles ne reçoivent pas l'annonce. Seule l'écoute de la room
  complète (D22) l'entend (`PrintJSON` « Collect » / « Release », envoyé juste avant les checks) : les checks entendus
  dans les 5 s qui suivent, pour le joueur qui collecte ou depuis le monde qui release, sont écrits avec
  `"via": "collect"|"release"` dans `data/room_feed/<seed>/checks-*.jsonl`.
- Avant ce marquage (`bulk_tags_since` dans `state.json`) : une suite de checks vers un même joueur, à moins d'1 s
  d'écart, venant d'au moins 3 mondes, est un collect. Rattrapage par le tracker web : au moins 10 mondes pour un même
  joueur dans une coupure de moins d'1 h (sur la room de Romain : un seul cas, le collect de Mathcroft-Music).
- Utilisé par le but d'AEMinecraft (`GoalContext.bulk`) : advancements validés autrement comptés à part, avec une note.
  Sans la room complète (option `room_dashboard`), rien n'est repéré et ces checks comptent.
- Kills (kill_sanity) : ne comptent pas non plus pour le but (le mod ne compte que des advancements).

## D44 — Ce qui bloque un indice ne compte pas l'item caché derrière (2026-12-06, signalé par Romain)
- Constat : dans `romain_bw` (Pokemon Black and White, badges mélangés entre arènes), le Quake Badge est indiqué à
  « Icirrus Gym - Badge reward ». La page Indices et les besoins du but affichaient ce check « bloqué par Quake Badge » :
  vrai pour les règles (Route 6 → Chargestone Cave demande le Quake Badge), mais circulaire, et le vrai chemin restait
  caché (par l'est : Route 16 → Marvelous Bridge avec Blue Card, Route 11 → Opelucid City avec Oak's Letter, Tubeline
  Bridge avec Light/Dark Stone, puis Route 8 → Icirrus City). Pas d'erreur de logique de l'apworld ni de l'app.
- Le serveur de l'app envoie au worker, avec les checks à expliquer, l'item que chaque indice met sur ce check quand
  il est pour le même slot (`LogicRequest.placed`, `hinted_own_items`) : une copie de cet item est retirée des items
  à venir pour ce check (seulement si c'est la seule copie à venir, l'item ne compte plus seul). Aucune donnée en plus
  du hint lui-même (zéro spoiler).
- Les indices d'un item pour un autre slot ne changent rien : leur item ne débloque pas ce monde-ci.
