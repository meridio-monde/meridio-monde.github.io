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
