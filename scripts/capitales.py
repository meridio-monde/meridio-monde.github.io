"""Capitales pour les jeux. Sélection volontaire : sont laissés de côté les pays dont la capitale est contestée,
double ou en cours de changement (Israël, Palestine, Bolivie, Afrique du Sud, Indonésie, Guinée équatoriale…)."""
CAPITALES = {
    "Union européenne": "Allemagne:Berlin|Autriche:Vienne|Belgique:Bruxelles|Bulgarie:Sofia|Chypre:Nicosie|Croatie:Zagreb|Danemark:Copenhague|Espagne:Madrid|Estonie:Tallinn|"
        "Finlande:Helsinki|France:Paris|Grèce:Athènes|Hongrie:Budapest|Irlande:Dublin|Italie:Rome|Lettonie:Riga|Lituanie:Vilnius|Luxembourg:Luxembourg|Malte:La Valette|"
        "Pays-Bas:Amsterdam|Pologne:Varsovie|Portugal:Lisbonne|République tchèque:Prague|Roumanie:Bucarest|Slovaquie:Bratislava|Slovénie:Ljubljana|Suède:Stockholm",
    "Reste de l'Europe": "Albanie:Tirana|Andorre:Andorre-la-Vieille|Biélorussie:Minsk|Bosnie-Herzégovine:Sarajevo|Islande:Reykjavik|Liechtenstein:Vaduz|Macédoine du Nord:Skopje|"
        "Moldavie:Chisinau|Monténégro:Podgorica|Norvège:Oslo|Royaume-Uni:Londres|Russie:Moscou|Serbie:Belgrade|Suisse:Berne|Ukraine:Kiev",
    "Afrique": "Algérie:Alger|Angola:Luanda|Botswana:Gaborone|Burkina Faso:Ouagadougou|Cameroun:Yaoundé|Cap-Vert:Praia|Côte d'Ivoire:Yamoussoukro|Égypte:Le Caire|Éthiopie:Addis-Abeba|"
        "Gabon:Libreville|Ghana:Accra|Guinée:Conakry|Kenya:Nairobi|Libye:Tripoli|Madagascar:Antananarivo|Mali:Bamako|Maroc:Rabat|Mauritanie:Nouakchott|Mozambique:Maputo|Namibie:Windhoek|"
        "Niger:Niamey|Nigeria:Abuja|Ouganda:Kampala|République démocratique du Congo:Kinshasa|Rwanda:Kigali|Sénégal:Dakar|Somalie:Mogadiscio|Tanzanie:Dodoma|Tchad:N'Djamena|Togo:Lomé|"
        "Tunisie:Tunis|Zambie:Lusaka|Zimbabwe:Harare",
    "Amériques": "Argentine:Buenos Aires|Bahamas:Nassau|Brésil:Brasilia|Canada:Ottawa|Chili:Santiago|Colombie:Bogota|Costa Rica:San José|Cuba:La Havane|Équateur:Quito|États-Unis:Washington|"
        "Guatemala:Guatemala|Haïti:Port-au-Prince|Honduras:Tegucigalpa|Jamaïque:Kingston|Mexique:Mexico|Nicaragua:Managua|Panama:Panama|Paraguay:Asuncion|Pérou:Lima|"
        "République dominicaine:Saint-Domingue|Salvador:San Salvador|Uruguay:Montevideo|Venezuela:Caracas",
    "Asie et Moyen-Orient": "Afghanistan:Kaboul|Arabie saoudite:Riyad|Arménie:Erevan|Azerbaïdjan:Bakou|Bangladesh:Dacca|Cambodge:Phnom Penh|Chine:Pékin|Corée du Nord:Pyongyang|Corée du Sud:Séoul|"
        "Émirats arabes unis:Abou Dabi|Géorgie:Tbilissi|Inde:New Delhi|Irak:Bagdad|Iran:Téhéran|Japon:Tokyo|Jordanie:Amman|Kazakhstan:Astana|Koweït:Koweït|Laos:Vientiane|Liban:Beyrouth|"
        "Malaisie:Kuala Lumpur|Mongolie:Oulan-Bator|Népal:Katmandou|Oman:Mascate|Ouzbékistan:Tachkent|Pakistan:Islamabad|Philippines:Manille|Qatar:Doha|Syrie:Damas|Thaïlande:Bangkok|"
        "Turquie:Ankara|Vietnam:Hanoï",
    "Océanie": "Australie:Canberra|Fidji:Suva|Nouvelle-Zélande:Wellington|Papouasie-Nouvelle-Guinée:Port Moresby|Samoa:Apia|Tonga:Nuku'alofa|Vanuatu:Port-Vila",
}
ZONES = {z: [tuple(x.split(":")) for x in v.split("|")] for z, v in CAPITALES.items()}
FACILES = {"Luxembourg", "Guatemala", "Panama", "Koweït", "Andorre", "Salvador"}  # réponse contenue dans la question : dans la liste, pas dans les jeux

# latitude,longitude de chaque capitale, dans l'ordre des listes ci-dessus (globe 3D des jeux)
_XY = {
    "Union européenne": "52.5,13.4|48.2,16.4|50.8,4.4|42.7,23.3|35.2,33.4|45.8,16|55.7,12.6|40.4,-3.7|59.4,24.8|60.2,24.9|48.9,2.4|38,23.7|47.5,19|53.3,-6.3|41.9,12.5|56.9,24.1|54.7,25.3|49.6,6.1|35.9,14.5|"
        "52.4,4.9|52.2,21|38.7,-9.1|50.1,14.4|44.4,26.1|48.1,17.1|46.1,14.5|59.3,18.1",
    "Reste de l'Europe": "41.3,19.8|42.5,1.5|53.9,27.6|43.9,18.4|64.1,-21.9|47.1,9.5|42,21.4|47,28.9|42.4,19.3|59.9,10.8|51.5,-0.1|55.8,37.6|44.8,20.5|46.9,7.4|50.5,30.5",
    "Afrique": "36.8,3.1|-8.8,13.2|-24.7,25.9|12.4,-1.5|3.9,11.5|14.9,-23.5|6.8,-5.3|30,31.2|9,38.7|0.4,9.5|5.6,-0.2|9.5,-13.7|-1.3,36.8|32.9,13.2|-18.9,47.5|12.6,-8|34,-6.8|18.1,-16|-26,32.6|-22.6,17.1|"
        "13.5,2.1|9.1,7.5|0.3,32.6|-4.3,15.3|-1.9,30.1|14.7,-17.5|2,45.3|-6.2,35.7|12.1,15|6.1,1.2|36.8,10.2|-15.4,28.3|-17.8,31",
    "Amériques": "-34.6,-58.4|25,-77.3|-15.8,-47.9|45.4,-75.7|-33.4,-70.7|4.7,-74.1|9.9,-84.1|23.1,-82.4|-0.2,-78.5|38.9,-77|14.6,-90.5|18.5,-72.3|14.1,-87.2|18,-76.8|19.4,-99.1|12.1,-86.3|9,-79.5|-25.3,-57.6|"
        "-12,-77|18.5,-69.9|13.7,-89.2|-34.9,-56.2|10.5,-66.9",
    "Asie et Moyen-Orient": "34.5,69.2|24.7,46.7|40.2,44.5|40.4,49.9|23.8,90.4|11.6,104.9|39.9,116.4|39,125.8|37.6,127|24.5,54.4|41.7,44.8|28.6,77.2|33.3,44.4|35.7,51.4|35.7,139.7|31.9,35.9|51.2,71.4|29.4,48|18,102.6|"
        "33.9,35.5|3.1,101.7|47.9,106.9|27.7,85.3|23.6,58.4|41.3,69.2|33.7,73|14.6,121|25.3,51.5|33.5,36.3|13.8,100.5|39.9,32.9|21,105.8",
    "Océanie": "-35.3,149.1|-18.1,178.4|-41.3,174.8|-9.4,147.2|-13.8,-171.8|-21.1,-175.2|-17.7,168.3",
}
XY = {}
for _z, _v in _XY.items():
    _p = [tuple(map(float, x.split(","))) for x in _v.split("|")]
    assert len(_p) == len(ZONES[_z]), _z
    XY.update({pays: xy for (pays, _), xy in zip(ZONES[_z], _p)})
