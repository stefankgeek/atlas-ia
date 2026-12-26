"""Blocs prêts à poser et modèles de pages (v0.45.0). Les textes disent ce qu'il faut écrire : aucun avis, prix ou chiffre inventé."""

BLOCS = {
    "galerie": ("Galerie", "Six images, la première en grand. Clique sur une image en mode Retoucher pour mettre ta photo.", """<section id="galerie">
<h2>En images</h2>
<div class="galerie">
<figure data-image="collines" data-graine="1"><figcaption>Légende</figcaption></figure>
<figure data-image="formes" data-graine="2"></figure>
<figure data-image="vagues" data-graine="3"></figure>
<figure data-image="soleil" data-graine="4"></figure>
<figure data-image="feuilles" data-graine="5"></figure>
<figure data-image="arcs" data-graine="6"></figure>
</div>
</section>"""),
    "tarifs": ("Tarifs", "Trois offres, dont une mise en avant.", """<section id="tarifs">
<h2>Tarifs</h2>
<div class="tarifs">
<article><h3>Première offre</h3><p class="prix">00 €</p><ul><li>Ce qui est compris</li><li>Un autre avantage</li></ul><a class="btn" href="#contact">Choisir</a></article>
<article class="choix"><h3>Offre conseillée</h3><p class="prix">00 €</p><ul><li>Ce qui est compris</li><li>Un autre avantage</li><li>Un avantage de plus</li></ul><a class="btn" href="#contact">Choisir</a></article>
<article><h3>Offre complète</h3><p class="prix">00 €</p><ul><li>Ce qui est compris</li><li>Un autre avantage</li></ul><a class="btn" href="#contact">Choisir</a></article>
</div>
</section>"""),
    "avis": ("Avis", "Trois emplacements pour de vrais avis de tes clients.", """<section id="avis">
<h2>Ils en parlent</h2>
<div class="avis">
<figure><blockquote>Colle ici l'avis d'un vrai client.</blockquote><cite>Son prénom, sa ville</cite></figure>
<figure><blockquote>Colle ici un deuxième avis.</blockquote><cite>Son prénom, sa ville</cite></figure>
<figure><blockquote>Colle ici un troisième avis.</blockquote><cite>Son prénom, sa ville</cite></figure>
</div>
</section>"""),
    "faq": ("Questions fréquentes", "Des questions qui se déplient.", """<section id="questions">
<h2>Questions fréquentes</h2>
<details open><summary>Une question qu'on te pose souvent</summary><p>Ta réponse, en deux ou trois phrases.</p></details>
<details><summary>Une deuxième question</summary><p>Ta réponse.</p></details>
<details><summary>Une troisième question</summary><p>Ta réponse.</p></details>
</section>"""),
    "acces": ("Plan d'accès", "L'adresse et un lien qui ouvre l'itinéraire dans OpenStreetMap.", """<section id="acces">
<h2>Nous trouver</h2>
<div class="acces">
<div><address>Ton adresse<br>Code postal et ville</address><a class="btn" href="https://www.openstreetmap.org/search?query=Ton%20adresse"><i data-icone="map-pin"></i>Ouvrir l'itinéraire</a></div>
<figure class="visuel" data-image="blocs" data-icone="map-pin"></figure>
</div>
</section>"""),
    "contact": ("Formulaire", "Prépare un e-mail dans la messagerie du visiteur. Indique ton adresse dans l'atelier.", """<section id="contact">
<h2>Nous écrire</h2>
<form data-mail="">
<label>Nom<input name="Nom" autocomplete="name" required></label>
<label>E-mail<input name="E-mail" type="email" autocomplete="email" required></label>
<label>Message<textarea name="Message" required></textarea></label>
<button type="submit">Préparer le message</button>
</form>
</section>"""),
    "chiffres": ("Chiffres clés", "Trois grands chiffres. Remplace-les par les tiens.", """<section class="bande" id="chiffres">
<dl class="chiffres">
<div><dt>Ce que compte ce chiffre</dt><dd>00</dd></div>
<div><dt>Un deuxième chiffre</dt><dd>00</dd></div>
<div><dt>Un troisième chiffre</dt><dd>00</dd></div>
</dl>
</section>"""),
    "etapes": ("Étapes", "Comment ça se passe, en trois étapes.", """<section id="etapes">
<h2>Comment ça se passe</h2>
<ol class="etapes">
<li><h3>Première étape</h3><p>Ce que fait la personne.</p></li>
<li><h3>Deuxième étape</h3><p>Ce qui se passe ensuite.</p></li>
<li><h3>Dernière étape</h3><p>Le résultat.</p></li>
</ol>
</section>"""),
    "horaires": ("Horaires", "Une bande de couleur avec les jours et les heures.", """<section class="bande" id="horaires">
<h2>Horaires</h2>
<dl class="horaires">
<div><dt>Lundi à vendredi</dt><dd>00 h à 00 h</dd></div>
<div><dt>Samedi</dt><dd>00 h à 00 h</dd></div>
<div><dt>Dimanche</dt><dd>Fermé</dd></div>
</dl>
</section>"""),
    "equipe": ("Équipe", "Trois portraits ronds, avec le nom et le rôle.", """<section id="equipe">
<h2>L'équipe</h2>
<div class="equipe">
<div><figure class="visuel" data-image="soleil" data-graine="a" data-icone="user"></figure><h3>Prénom</h3><p>Son rôle</p></div>
<div><figure class="visuel" data-image="arcs" data-graine="b" data-icone="user"></figure><h3>Prénom</h3><p>Son rôle</p></div>
<div><figure class="visuel" data-image="formes" data-graine="c" data-icone="user"></figure><h3>Prénom</h3><p>Son rôle</p></div>
</div>
</section>"""),
    "cartes": ("Cartes", "Trois cartes avec une icône, un titre et un texte.", """<section>
<h2>Nos points forts</h2>
<div class="cartes">
<article><i data-icone="heart"></i><h3>Premier point</h3><p>Une phrase qui l'explique.</p></article>
<article><i data-icone="star"></i><h3>Deuxième point</h3><p>Une phrase qui l'explique.</p></article>
<article><i data-icone="check"></i><h3>Troisième point</h3><p>Une phrase qui l'explique.</p></article>
</div>
</section>"""),
    "duo": ("Texte et image", "Un paragraphe à côté d'une image.", """<section>
<div class="duo">
<div><h2>Un titre qui dit l'essentiel</h2><p>Deux ou trois phrases pour raconter ton histoire.</p></div>
<figure class="visuel" data-image="collines"></figure>
</div>
</section>"""),
    "appel": ("Appel à l'action", "Une bande de couleur avec un bouton.", """<section class="bande">
<h2>Une phrase qui donne envie</h2>
<p><a class="btn" href="#contact">Le bouton</a></p>
</section>"""),
}

# Contenu d'une page ajoutée au site : blocs posés sous son titre.
PAGES = {"vide": ("Page simple", ["duo"]), "services": ("Services et tarifs", ["cartes", "tarifs", "faq"]), "galerie": ("Galerie", ["galerie"]),
         "apropos": ("À propos", ["duo", "chiffres", "equipe"]), "contact": ("Contact", ["contact", "horaires", "acces"])}
