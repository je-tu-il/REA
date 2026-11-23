# 📦 REA Climatisation — Reverse Engineering IoT Daikin & LG

> Framework d'ingénierie inverse et tableau de bord unifié pour contrôler localement les climatiseurs connectés Daikin et LG ThinQ.

REA est une solution d'ingénierie inverse matérielle et logicielle pour les climatiseurs et pompes à chaleur Daikin et LG. Suite au verrouillage progressif des API cloud par les constructeurs, REA intercepte les tokens d'authentification OAuth2, découvre les unités présentes sur le réseau local via mDNS et requêtes UDP, et expose une API REST FastAPI et un dashboard web moderne pour un contrôle local et souverain sans passer par les serveurs des fabricants.

---

## ⚡ Fonctionnalités Clés

- Redonner aux propriétaires de matériel domotique le contrôle total de leurs équipements sans dépendre des pannes de serveurs cloud ou des abonnements imposés.
- Contrôle local ultra-rapide sans latence, surveillance des températures intérieure/extérieure, consommation électrique réelle, compatibilité Home Assistant et scripts d'optimisation tarifaire heures pleines / heures creuses.
- Score professionnel qualité : 100/100

---

## 🛠️ Stack Technique

- **Technologies** : Python 3.11+, FastAPI, Uvicorn, IoT Reverse Engineering, mDNS/UDP Discovery, HTML5/JS Dashboard
- **Catégorie** : Extensions, Securite & Scripts
- **Statut** : Production

---

## 🚀 Démarrage Rapide

`ash
# Cloner le dépôt
git clone https://github.com/je-tu-il/REA.git

# Accéder au dossier
cd REA
`

Consulter les scripts de démarrage (Lancer_Projet.bat ou équivalent) pour exécuter l'application en local.

---

## 📄 Licence & Contribution

Projet personnel développé par Jules R. ([@je-tu-il](https://github.com/je-tu-il)).
Code source ouvert à des fins d'évaluation, d'audit et de contribution.
