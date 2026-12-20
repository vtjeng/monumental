'use strict';
// Dimensions of the locally hosted photographs reserve space before decoding.
const photographs = {
  "2": {
    "url": "https://commons.wikimedia.org/wiki/File:Bodhi_Ajanta.jpg",
    "author": "Unknown photographer",
    "license": "Public domain",
    "licenseUrl": "https://creativecommons.org/publicdomain/mark/1.0/",
    "caption": "Padmapani holding the lotus",
    "crop": false,
    "via": "Hugh Honour and John Fleming, Historia mundial del arte (2002)",
    "width": 800,
    "height": 1151
  },
  "8": {
    "url": "https://commons.wikimedia.org/wiki/File:Trimurti_Sadashiva_in_Cave_1_of_Elephanta_Cave.jpg",
    "author": "Saankav",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "The three faces of Shiva",
    "crop": true,
    "width": 1536,
    "height": 1024
  },
  "9": {
    "url": "https://commons.wikimedia.org/wiki/File:View_of_the_Rani-ki-Vav_from_the_fourth_level_of_the_step_well.jpg",
    "author": "Santanu Sen",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "Pillared galleries from the fourth level of Rani ki Vav",
    "crop": false,
    "width": 1500,
    "height": 1000
  },
  "10": {
    "url": "https://commons.wikimedia.org/wiki/File:Arjuna_Penance_and_the_Elephants_Mahabalipuram_Tamil_Nadu_India.jpg",
    "author": "N. Vivekananthamoorthy",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "Elephants and their calves on the Great Relief",
    "crop": true,
    "width": 1536,
    "height": 1024
  },
  "13": {
    "url": "https://commons.wikimedia.org/wiki/File:Ceiling_of_Jain_temple_(i.e._Luna_Vasahi)_-_DPLA_-_7c02337ae8b199a5f1a3f65490250ecb.jpg",
    "author": "Colin Roderick Murray",
    "license": "Public domain (US)",
    "licenseUrl": "https://rightsstatements.org/page/NoC-US/1.0/",
    "caption": "The carved marble ceiling at Luna Vasahi",
    "crop": true,
    "via": "Bourne & Shepherd, 1872–73 · Boston Public Library",
    "width": 1536,
    "height": 1280
  },
  "14": {
    "url": "https://commons.wikimedia.org/wiki/File:Alchi_Monastery_Sumtsek_Gompa.jpg",
    "author": "Prof Ranga Sai",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "Carved timber above the Sumtsek entrance",
    "crop": true,
    "width": 1536,
    "height": 1024
  },
  "16": {
    "url": "https://commons.wikimedia.org/wiki/File:Sun_Temple,_Modhera.jpg",
    "author": "Prayash Giria",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0/",
    "caption": "The assembly hall across the Surya Kund",
    "crop": true,
    "width": 1600,
    "height": 875
  },
  "17": {
    "url": "https://commons.wikimedia.org/wiki/File:Reclining_Buddha,_Cave_No._26,_Ajanta_Caves.jpg",
    "author": "Ronakshah1990",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "The reclining Buddha and mourners",
    "crop": true,
    "width": 1536,
    "height": 982
  },
  "19": {
    "url": "https://commons.wikimedia.org/wiki/File:View_of_Shore_Temple.jpg",
    "author": "Ajaybeny1989",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "The two Shiva shrines and the row of Nandi bulls",
    "crop": true,
    "width": 1440,
    "height": 960
  },
  "21": {
    "url": "https://commons.wikimedia.org/wiki/File:The_Gommateshwara_Statue_(Close_up),_Shravanabelagola.jpg",
    "author": "Rohit14400",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "Head of the Bahubali monolith, Shravanabelagola",
    "crop": true,
    "width": 1440,
    "height": 960
  },
  "22": {
    "url": "https://commons.wikimedia.org/wiki/File:Khajuraho-Lakshmana_temple.JPG",
    "author": "Christopher Voitus",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0/",
    "caption": "The entrance stair and two corner shrines at Khajuraho",
    "crop": false,
    "width": 1024,
    "height": 768
  },
  "23": {
    "url": "https://commons.wikimedia.org/wiki/File:KailasanatharTemple-Kanchipuram-Tamilnadu-JM09.jpg",
    "author": "Jmadhu",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "Lion pillars along the enclosure wall",
    "crop": false,
    "width": 1440,
    "height": 1004
  },
  "24": {
    "url": "https://commons.wikimedia.org/wiki/File:Temple_No_3_at_Nalanda_Mahavihara.jpg",
    "author": "Subhadip Mukherjee (Indianvagabond)",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "Votive stupas below Temple No. 3 at Nalanda",
    "crop": false,
    "width": 1536,
    "height": 1025
  },
  "25": {
    "url": "https://commons.wikimedia.org/wiki/File:Tabo_mud_monastery.jpg",
    "author": "Mdipa",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "The earthen temples and chortens at Tabo",
    "crop": true,
    "width": 1536,
    "height": 1024
  },
  "26": {
    "url": "https://commons.wikimedia.org/wiki/File:12th_century_horse_chariot_carving_Airavatesvara_Temple_Darasuram_Tamil_Nadu.jpg",
    "author": "Ashwin Kumar",
    "license": "CC BY-SA 2.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/2.0/",
    "caption": "The stone horse and chariot wheel",
    "crop": false,
    "width": 1440,
    "height": 954
  },
  "28": {
    "url": "https://commons.wikimedia.org/wiki/File:TK26-10-GKC-Brihadisvara_temple_vimanam_from_West.jpg",
    "author": "VasuVR",
    "license": "CC BY 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by/4.0/",
    "caption": "The sanctuary tower seen from the west",
    "crop": true,
    "width": 1344,
    "height": 1344
  },
  "31": {
    "url": "https://commons.wikimedia.org/wiki/File:Temple_Tank_%28Sivaganga%29%2C_Nataraja_Temple_-_panoramio.jpg",
    "author": "Gabriele Giuseppini",
    "license": "CC BY 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by/3.0/",
    "caption": "A gateway tower above the Sivaganga tank",
    "crop": false,
    "width": 1440,
    "height": 1080
  },
  "32": {
    "url": "https://commons.wikimedia.org/wiki/File:Mukteswar_temple_is_clearly_visible_through_beautiful_gate.jpg",
    "author": "Sanjeetkunu",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "The temple roof framed by the carved torana",
    "crop": true,
    "width": 1536,
    "height": 896
  },
  "34": {
    "url": "https://commons.wikimedia.org/wiki/File:Front_side_of_the_Dashavatara_Temple_in_Deogarh.jpg",
    "author": "Work2win",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "Steps to the reclining Vishnu relief at Deogarh",
    "crop": false,
    "width": 1536,
    "height": 1152
  },
  "36": {
    "url": "https://commons.wikimedia.org/wiki/File:15th_century_Hazara_Rama_temple_outer_wall_with_Maha_Ramanavami_procession,_Hampi_Hindu_monuments_Karnataka.jpg",
    "author": "Ms Sarah Welch",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "Processional friezes on the outer wall of the Hazara Rama temple, Hampi",
    "crop": false,
    "width": 1440,
    "height": 1080
  },
  "37": {
    "url": "https://commons.wikimedia.org/wiki/File:Chand_Baori_-_Abhaneri_2.jpg",
    "author": "Kumarnish82",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "Zigzag flights of steps at Chand Baori",
    "crop": true,
    "width": 1024,
    "height": 600
  },
  "40": {
    "url": "https://commons.wikimedia.org/wiki/File:Ramappa_Temple,_Palampet,_Mulugu_district_-_Exterior_view_(2025).jpg",
    "author": "Orugallu Andhalu",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "Pillared hall and sanctuary tower of the Ramappa temple, Palampet",
    "crop": false,
    "width": 1280,
    "height": 720
  },
  "43": {
    "url": "https://commons.wikimedia.org/wiki/File:Udayagiri_Caves,_cave_5,_Vishnu_as_Varaha_Avatar_(9839977024).jpg",
    "author": "Arian Zwegers",
    "license": "CC BY 2.0",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.0/",
    "caption": "Varaha lifting the Earth goddess",
    "crop": false,
    "width": 1024,
    "height": 1536
  },
  "46": {
    "url": "https://commons.wikimedia.org/wiki/File:Group_of_Temples_Aihole_(20169954306).jpg",
    "author": "Ashwin Kumar",
    "license": "CC BY-SA 2.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/2.0/",
    "caption": "Colonnade around the apse of the Durga temple, Aihole",
    "crop": false,
    "width": 1440,
    "height": 954
  },
  "47": {
    "url": "https://commons.wikimedia.org/wiki/File:64_YOGINI_TEMPLE,_HIRAPUR,_ODISHA.jpg",
    "author": "Devasish Nandy",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "The circular stone enclosure of the Yogini temple",
    "crop": false,
    "width": 1536,
    "height": 1020
  },
  "50": {
    "url": "https://commons.wikimedia.org/wiki/File:Unakoti_5.jpg",
    "author": "Barunghosh",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "caption": "The eyes and curling moustache of Kala Bhairava",
    "crop": false,
    "width": 1536,
    "height": 1152
  }
};
