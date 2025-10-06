import json
from datetime import datetime
from flask import Flask, render_template, request, redirect, flash, url_for, session

# --- Chargement des données ---
def loadClubs():
    with open('clubs.json') as c:
        return json.load(c)['clubs']

def loadCompetitions():
    with open('competitions.json') as comps:
        return json.load(comps)['competitions']

# --- Configuration Flask ---
app = Flask(__name__)
app.secret_key = 'something_special'

competitions = loadCompetitions()
clubs = loadClubs()

# --- Page d’accueil ---
@app.route('/')
def index():
    # Si déjà connecté, rediriger directement
    if 'club_email' in session:
        club = next((c for c in clubs if c['email'] == session['club_email']), None)
        if club:
            return redirect(url_for('showSummary'))
    return render_template('index.html')


# --- Connexion + Tableau de bord ---
@app.route('/showSummary', methods=['POST', 'GET'])
def showSummary():
    """
    Page d’accueil après connexion.
    Gère à la fois POST (connexion) et GET (retour depuis d’autres pages).
    """
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        club = next((club for club in clubs if club['email'].lower() == email), None)

        if not email:
            flash("Veuillez entrer votre adresse email.")
            return redirect(url_for('index'))

        if not club:
            flash("Email invalide. Veuillez réessayer.")
            return redirect(url_for('index'))

        # ✅ Enregistrer la session utilisateur
        session['club_email'] = club['email']
        flash(f"Bienvenue {club['name']} ! Vous êtes connecté à votre espace.")
        return redirect(url_for('showSummary'))

    # Si déjà connecté (GET)
    if 'club_email' in session:
        club = next((c for c in clubs if c['email'] == session['club_email']), None)
        if club:
            return render_template('welcome.html', club=club, competitions=competitions, clubs=clubs)

    flash("Veuillez vous connecter pour accéder à votre tableau de bord.")
    return redirect(url_for('index'))


# --- Page de réservation ---
@app.route('/book/<competition>/<club>')
def book(competition, club):
    foundClub = next((c for c in clubs if c['name'] == club), None)
    foundCompetition = next((c for c in competitions if c['name'] == competition), None)

    if not foundClub:
        flash(f"Erreur : club '{club}' introuvable.")
        return redirect(url_for('index'))

    if not foundCompetition:
        flash(f"Erreur : compétition '{competition}' introuvable.")
        return render_template('welcome.html', club=foundClub, competitions=competitions, clubs=clubs)

    try:
        comp_date = datetime.strptime(foundCompetition['date'], "%Y-%m-%d %H:%M:%S")
        if comp_date < datetime.now():
            flash(f"La compétition '{foundCompetition['name']}' est déjà terminée.")
            return render_template('welcome.html', club=foundClub, competitions=competitions, clubs=clubs)
    except ValueError:
        flash("Erreur : format de date de compétition invalide.")
        return render_template('welcome.html', club=foundClub, competitions=competitions, clubs=clubs)

    try:
        available_places = int(foundCompetition['numberOfPlaces'])
    except (ValueError, TypeError):
        available_places = 0

    if available_places <= 0:
        flash(f"Aucune place disponible pour '{foundCompetition['name']}'.")
        return render_template('welcome.html', club=foundClub, competitions=competitions, clubs=clubs)

    return render_template('booking.html', club=foundClub, competition=foundCompetition)


# --- Achat de places ---
@app.route('/purchasePlaces', methods=['POST'])
def purchasePlaces():
    comp_name = request.form.get('competition', '')
    club_name = request.form.get('club', '')
    raw_places = request.form.get('places', '').strip()

    competition = next((c for c in competitions if c['name'] == comp_name), None)
    club = next((c for c in clubs if c['name'] == club_name), None)

    if not competition or not club:
        flash("Erreur : club ou compétition introuvable.")
        return redirect(url_for('index'))

    try:
        places_required = int(raw_places)
    except ValueError:
        places_required = -1

    try:
        available_places = int(competition['numberOfPlaces'])
    except (ValueError, TypeError):
        flash("Erreur de données : nombre de places invalide pour cette compétition.")
        return render_template('welcome.html', club=club, competitions=competitions, clubs=clubs)

    try:
        club_points = int(club['points'])
    except (ValueError, TypeError):
        flash("Erreur de données : solde de points invalide pour ce club.")
        return render_template('welcome.html', club=club, competitions=competitions, clubs=clubs)

    bookings = competition.setdefault('bookings', {})
    already_booked = int(bookings.get(club['name'], 0))

    if places_required <= 0:
        flash("Erreur : le nombre de places doit être un entier positif.")
        return render_template('welcome.html', club=club, competitions=competitions, clubs=clubs)

    if already_booked + places_required > 12:
        restant_autorise = max(0, 12 - already_booked)
        flash(
            f"Un club ne peut pas réserver plus de 12 places au total pour « {competition['name']} ». "
            f"Déjà réservées : {already_booked}. Vous pouvez encore réserver {restant_autorise} place(s)."
        )
        return render_template('welcome.html', club=club, competitions=competitions, clubs=clubs)

    if places_required > available_places:
        flash(f"Erreur : il ne reste que {available_places} place(s) disponible(s) pour « {competition['name']} ».") 
        return render_template('welcome.html', club=club, competitions=competitions, clubs=clubs)

    if places_required > club_points:
        flash(f"Erreur : points insuffisants. Solde : {club_points} / Requis : {places_required}.")
        return render_template('welcome.html', club=club, competitions=competitions, clubs=clubs)

    # ✅ Mise à jour après succès
    competition['numberOfPlaces'] = available_places - places_required
    club['points'] = club_points - places_required
    bookings[club['name']] = already_booked + places_required

    flash(
        f"Réservation réussie 🎉 Vous avez réservé {places_required} place(s) pour « {competition['name']} ». "
        f"Places restantes : {competition['numberOfPlaces']} — Points restants : {club['points']}."
    )
    return render_template('welcome.html', club=club, competitions=competitions, clubs=clubs)


# --- Classement public ---
@app.route('/points')
def showPoints():
    return render_template('points.html', clubs=clubs)


# --- Déconnexion ---
@app.route('/logout')
def logout():
    if 'club_email' in session:
        session.pop('club_email', None)
        flash("Déconnexion réussie. À bientôt 👋")
    return redirect(url_for('index'))
