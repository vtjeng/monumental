'use strict';
// Each drawing is an individual building in buildings.webp.
// Schematic positions in percent, north up. Separate close neighbours for legibility.
const complexes={
 3:[
  {"photo":101,"drawing":[5,43,246,170],"label":"金堂","x":40,"y":35,"note":"The hall shelters a bronze group of the Buddha and two attendants beneath a canopy. Outside, the upper gallery steps back, exposing the roof over the lower one."},
  {"photo":102,"drawing":[314,5,140,246],"label":"五重塔","x":21,"y":72,"note":"The five roofs taper towards the spire, but some of the oldest work is at ground level. Clay figures made in 711 tell stories from the life of the Buddha."},
  {"photo":103,"drawing":[517,34,246,188],"label":"夢殿","x":79,"y":30,"note":"The octagonal hall stands on the site of Prince Shōtoku’s private palace. Monks still hold services here in his memory."}
 ],
 4:[
  {"photo":4,"drawing":[773,46,246,164],"label":"大仏殿","x":27,"y":29,"note":"The hall has twice burnt down since Emperor Shōmu commissioned the Great Buddha. Above the central doors, a small window opens at the level of the Buddha’s face."},
  {"photo":104,"drawing":[1029,47,246,162],"label":"南大門","x":27,"y":76,"note":"The gate had to accommodate two colossal wooden guardians. Temple records credit the sculptors with finishing the pair in just 69 days."},
  {"photo":105,"drawing":[5,304,246,160],"label":"二月堂","x":74,"y":23,"note":"Each March, monks carry torches along the veranda during rites of repentance that the temple traces back to 752."},
  {"photo":106,"drawing":[261,322,246,124],"label":"法華堂","x":71,"y":65,"note":"Tōdai-ji’s oldest building takes its name from the Lotus Sutra ceremony once held here in the third month of the year."}
 ],
 6:[
  {"photo":6,"drawing":[517,287,246,193],"label":"陽明門","x":46,"y":73,"note":"More than 500 figures cover the gate. Look among the sages and mythical beasts for children at play."},
  {"photo":107,"drawing":[773,321,246,126],"label":"本殿","x":55,"y":26,"note":"The sanctuary enshrines Tokugawa Ieyasu as a deity. A short room joins it to the worship hall, bringing three buildings under a continuous roof."}
 ],
 8:[
  {"photo":108,"drawing":[1029,330,246,108],"label":"古書院","x":25,"y":41,"note":"A bamboo platform extends out from the veranda. When the screens slide back, the room opens towards the pond for moon viewing."},
  {"photo":109,"drawing":[5,566,246,148],"label":"松琴亭","x":75,"y":57,"note":"Tea guests entered through a low opening. From inside they could see the prince’s residence across the pond, framed by the pavilion itself."}
 ],
 11:[
  {"photo":11,"drawing":[261,565,246,150],"label":"銀閣","x":28,"y":68,"note":"The two storeys had different uses. The lower floor has the proportions of a residence, while the upper floor houses a shrine to Kannon."},
  {"photo":110,"drawing":[517,563,246,153],"label":"東求堂","x":72,"y":30,"note":"Yoshimasa kept an image of Amida Buddha in this private chapel. Its low roof gives few clues to the rooms tucked behind the sliding screens."}
 ],
 12:[
  {"photo":111,"drawing":[773,575,246,129],"label":"大広間","x":30,"y":28,"note":"Here in 1867 the last shogun consulted men from forty domains about returning power to the emperor. A change in floor level set his seat above his visitors."},
  {"photo":12,"drawing":[1029,575,246,129],"label":"唐門","x":70,"y":71,"note":"The Karamon announced the entrance to the shogun’s palace. Look beneath the curved gable for the carved animals that guard the approach."}
 ],
 15:[
  {"photo":15,"drawing":[5,802,246,188],"label":"大天守","x":30,"y":35,"note":"Five tiers of roofs conceal six floors. The castle’s defenders could cover the full width of the moat with matchlock fire."},
  {"photo":112,"drawing":[261,793,246,206],"label":"月見櫓","x":72,"y":67,"note":"The builders left out the firing ports. Attendants could remove the sliding shutters so that guests seated on the mats could see the moon rise in the east."}
 ],
 23:[
  {"photo":23,"drawing":[555,773,169,246],"label":"五重塔","x":72,"y":68,"note":"The imperial family commissioned the pagoda in memory of Emperor Daigo. Completed in 951, it is the oldest wooden building in Kyoto."},
  {"photo":115,"drawing":[773,839,246,114],"label":"表書院","x":28,"y":29,"note":"The room overlooks the garden Toyotomi Hideyoshi designed for his cherry-blossom gathering in 1598. Open shutters turn the long side of the room into a viewing stand."}
 ],
 51:[
  {"photo":51,"drawing":[1042,773,220,246],"label":"多宝塔","x":64,"y":26,"note":"This is Japan’s oldest surviving example of a tahōtō. A rounded upper storey rests on a square lower one, each with its own roof."},
  {"photo":113,"drawing":[5,1060,246,184],"label":"本堂","x":33,"y":72,"note":"Legend has it that Murasaki Shikibu conceived The Tale of Genji here while looking at the full moon. The main hall stands high above the rocks that give the temple its name."}
 ],
 55:[
  {"photo":55,"drawing":[261,1083,246,137],"label":"飛雲閣","x":72,"y":68,"note":"The pavilion takes its name from the way its roofs seem to float above one another. On the first storey two unlike gables sit side by side above the water."},
  {"photo":114,"drawing":[517,1085,246,134],"label":"御影堂","x":28,"y":30,"note":"The temple holds its major ceremonies here before a wooden image of Shinran. The great roof shelters a congregation spread across a single broad floor."}
 ]
};

// Additional photographs for the building guide.
const buildingPhotos={
  "101": {
    "url": "https://commons.wikimedia.org/wiki/File:Horyu-ji11s3200.jpg",
    "author": "663highland",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "width": 1280,
    "height": 853
  },
  "102": {
    "url": "https://commons.wikimedia.org/wiki/File:Horyu-ji48n4350.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "width": 933,
    "height": 1400
  },
  "103": {
    "url": "https://commons.wikimedia.org/wiki/File:Horyu-ji36s3200.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "width": 1280,
    "height": 853
  },
  "104": {
    "url": "https://commons.wikimedia.org/wiki/File:TodaijiNandaimon0185.jpg",
    "author": "Fg2",
    "license": "Public domain",
    "licenseUrl": "https://creativecommons.org/publicdomain/mark/1.0/",
    "width": 1280,
    "height": 917
  },
  "105": {
    "url": "https://commons.wikimedia.org/wiki/File:Todaiji07s3200.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "width": 1280,
    "height": 857
  },
  "106": {
    "url": "https://commons.wikimedia.org/wiki/File:Todaiji10s3200.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "width": 1280,
    "height": 857
  },
  "107": {
    "url": "https://commons.wikimedia.org/wiki/File:NikkoKaramonHaidenHonden.jpg",
    "author": "Fg2",
    "license": "Public domain",
    "licenseUrl": "https://creativecommons.org/publicdomain/mark/1.0/",
    "width": 1280,
    "height": 853
  },
  "108": {
    "url": "https://commons.wikimedia.org/wiki/File:Shoin.jpg",
    "author": "Raphael Azevedo Franca",
    "license": "Public domain",
    "licenseUrl": "https://creativecommons.org/publicdomain/mark/1.0/",
    "width": 1280,
    "height": 851
  },
  "109": {
    "url": "https://commons.wikimedia.org/wiki/File:Katsura_Rikyu_(3263856167).jpg",
    "author": "KimonBerlin",
    "license": "CC BY-SA 2.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/2.0",
    "width": 1280,
    "height": 853
  },
  "110": {
    "url": "https://commons.wikimedia.org/wiki/File:T%C5%8Dgu-d%C5%8D_of_Jish%C5%8D-ji_(Ginkaku-ji)_20260921.jpg",
    "author": "掬茶",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "width": 1280,
    "height": 853
  },
  "111": {
    "url": "https://commons.wikimedia.org/wiki/File:Nijo_Castle_Ninomaru_02.JPG",
    "author": "Reggaeman",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0",
    "width": 1280,
    "height": 850
  },
  "112": {
    "url": "https://commons.wikimedia.org/wiki/File:Matsumoto_Castle_Keep_Tower_in_2014-8-14_No,24.JPG",
    "author": "Mti",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "width": 1280,
    "height": 720
  },
  "113": {
    "url": "https://commons.wikimedia.org/wiki/File:Ishiyamadera45n4272.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "width": 1280,
    "height": 853
  },
  "114": {
    "url": "https://commons.wikimedia.org/wiki/File:170216_Nishi_Honganji_Kyoto_Japan06n.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "width": 1280,
    "height": 853
  },
  "115": {
    "url": "https://commons.wikimedia.org/wiki/File:Main_Shoin_of_Sanboin_(131).jpg",
    "author": "Imperial Japanese Commission to the Panama-Pacific International Exposition",
    "license": "Public domain",
    "licenseUrl": "https://creativecommons.org/publicdomain/mark/1.0/",
    "via": "Japanese Temples and Their Treasures, 1915",
    "width": 1280,
    "height": 945
  }
};
