# Sico-GUI-2B sur un MacBook Intel, sans GPU

Test de l'agent Android **Sico-GUI** publié par Microsoft le **4 décembre 2026** (licence MIT).
Le modèle reçoit une capture d'écran et une consigne, et répond par une action JSON : tap, saisie, scroll, réponse.

- Annonce et fiche du modèle : <https://huggingface.co/microsoft/Sico-GUI-2B>
- Projet Sico : <https://github.com/microsoft/Sico>
- Prompt système officiel : [`prompts/system.txt`](prompts/system.txt), rendu depuis `system.j2` du harnais Sico (`scale_factor=1000`)

## Question testée

Un modèle 2B annoncé pour GPU (vLLM, bf16) peut-il piloter un écran Android **en local, sur CPU** ?

## Montage

| | |
|---|---|
| Machine | MacBook Pro 2020, Intel i7-1068NG7, 16 Go, **aucun GPU utilisé** |
| Moteur | llama.cpp compilé depuis les sources (commit `b8d32bd`, 17/12/2026), CPU seul, 4 threads |
| Poids | `Sico-GUI-2B-Q4_K_M.gguf` (1,2 Go) + `mmproj-Q8_0.gguf` (365 Mo), quantisation communautaire [Xylolabs/Sico-GUI-2B-GGUF](https://huggingface.co/Xylolabs/Sico-GUI-2B-GGUF) |
| Téléphone | **Simulé** : 3 écrans de Réglages Android (HTML → PNG 540×1200) et des zones cliquables dans [`phone/screens.json`](phone/screens.json) |
| Agent | [`agent.py`](agent.py), 120 lignes, bibliothèque standard Python uniquement |

À chaque étape, `agent.py` envoie la capture courante au serveur llama.cpp (API compatible OpenAI). Il lit l'action, convertit les coordonnées (0–1000) en pixels, regarde quel élément est sous le doigt et affiche l'écran suivant. Il s'arrête quand le modèle répond ou déclare la tâche terminée, et vérifie alors l'état réel du téléphone.

## Résultats (17/12/2026)

**Tâche « Turn on Wi-Fi » : 4 exécutions sur 4 réussies**, en 3 étapes à chaque fois.

| Étape | Écran vu | Action du modèle | Pixel | Élément touché | Temps |
|---|---|---|---|---|---|
| 1 | Réglages | `click [319, 220]` | (172, 264) | Network & internet | 19,6 s |
| 2 | Réseau | `click [898, 172]` | (485, 206) | Interrupteur Wi-Fi | 20,4 s |
| 3 | Wi-Fi activé | `status: complete` | | | 20,4 s |

Total : 60 à 71 s selon l'exécution. Environ 1 840 tokens d'entrée par étape, dont 1 165 tokens de prompt système mis en cache.
Journaux complets : [`runs/`](runs/).

**Question « What is the battery level? »** : réponse `82` en une étape (21 s). C'est correct, la valeur est affichée sur l'écran d'accueil.

## Ce que ça montre, ce que ça ne montre pas

- ✅ Le modèle 2B quantisé en Q4 reste précis au pixel près : le tap de l'étape 2 tombe sur l'interrupteur, pas seulement sur la ligne.
- ✅ Il tourne en local sur un portable de 2020 : environ 20 s par action, rien ne sort de la machine.
- ⚠️ À environ 20 s par action, le CPU suffit pour de l'automatisation en tâche de fond ou des tests d'UI, pas pour de l'interactif.
- ⚠️ Le téléphone est simulé : 3 écrans propres et une seule tâche courte. Les 41,1 % de Microsoft sur AndroidWorld portent sur 116 tâches réelles en émulateur. Ce test ne les reproduit pas.
- ⚠️ La température est à 0, donc les 4 exécutions identiques montrent que le résultat est stable, pas que le modèle est robuste.

## Reproduire

```bash
# 1. llama.cpp (CPU)
git clone --depth 1 https://github.com/ggml-org/llama.cpp && cd llama.cpp
cmake -B build -DGGML_METAL=OFF && cmake --build build -j 8 --target llama-server
# 2. modèle
curl -LO https://huggingface.co/Xylolabs/Sico-GUI-2B-GGUF/resolve/main/Sico-GUI-2B-Q4_K_M.gguf
curl -LO https://huggingface.co/Xylolabs/Sico-GUI-2B-GGUF/resolve/main/mmproj-Q8_0.gguf
# 3. serveur
./build/bin/llama-server -m Sico-GUI-2B-Q4_K_M.gguf --mmproj mmproj-Q8_0.gguf -c 8192 -t 4 --jinja --port 8080
# 4. agent (autre terminal)
python3 agent.py "Turn on Wi-Fi"
```

Pour régénérer les captures du téléphone : ouvrir `phone/screen.html?s=home|network|network_on` à 540×1200.

## Pour aller plus loin

Brancher `agent.py` sur un vrai émulateur : `adb exec-out screencap -p` pour la capture, `adb shell input tap x y` pour l'action. Le [harnais officiel Sico-GUI](https://github.com/microsoft/Sico/tree/main/evolution/model-evolver/sico-gui) fait déjà ce travail.
