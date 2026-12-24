#!/usr/bin/env bash
# Étape de construction sur Render : bash build.sh
set -o errexit
pip install --upgrade pip
pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
# Site de démonstration : crée les comptes et l'élection de démo une seule fois
if [ "$BDE_DEMO" = "True" ]; then
  python manage.py demo_data --ouvert --si-absente
fi
