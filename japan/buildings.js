'use strict';
// Each drawing is an individual building in buildings.webp.
// Schematic positions in percent, north up. Separate close neighbours for legibility.
const complexes={
 3:[
  {"photo":101,"drawing":[5,43,246,170],"label":"金堂","x":40,"y":35,"note":"Look under the two tiers of eaves. The upper gallery is set back, leaving the lower roof visible on all four sides."},
  {"photo":102,"drawing":[314,5,140,246],"label":"五重塔","x":21,"y":72,"note":"Count the five roofs from the bottom up. Each projects a little less than the one below."},
  {"photo":103,"drawing":[517,34,246,188],"label":"夢殿","x":79,"y":30,"note":"Follow the railing around the octagonal hall. Each change of direction lines up with a ridge in the roof."}
 ],
 4:[
  {"photo":4,"drawing":[773,46,246,164],"label":"大仏殿","x":27,"y":29,"note":"Two gold ornaments turn up at the ends of the ridge. Below them, a curved canopy marks the central entrance."},
  {"photo":104,"drawing":[1029,47,246,162],"label":"南大門","x":27,"y":76,"note":"Look up through the three openings. The horizontal beams pass through the great columns, leaving the frame exposed."},
  {"photo":105,"drawing":[5,304,246,160],"label":"二月堂","x":74,"y":23,"note":"The veranda runs along the hillside. Look beneath the floor to see the posts that carry it over the slope."},
  {"photo":106,"drawing":[261,322,246,124],"label":"法華堂","x":71,"y":65,"note":"Compare the white panels on the long side with the dark wooden doors at the front. A single roof covers both parts of the hall."}
 ],
 6:[
  {"photo":6,"drawing":[517,287,246,193],"label":"陽明門","x":46,"y":73,"note":"Look for the white columns beneath the deep band of carvings. The curved gable marks the passage through the gate."},
  {"photo":107,"drawing":[773,321,246,126],"label":"本殿","x":55,"y":26,"note":"The Karamon gate frames the approach to the worship hall. Behind it, a connecting chamber leads to the main sanctuary."}
 ],
 8:[
  {"photo":108,"drawing":[1029,330,246,108],"label":"古書院","x":25,"y":41,"note":"The white sliding panels meet at a right angle. Follow the line under them to see how the rooms stand above the garden."},
  {"photo":109,"drawing":[5,566,246,148],"label":"松琴亭","x":75,"y":57,"note":"The thatch comes down almost to the top of the openings. Thin posts leave the corner open to the garden."}
 ],
 11:[
  {"photo":11,"drawing":[261,565,246,150],"label":"銀閣","x":28,"y":68,"note":"Compare the straight lines of the lower shutters with the curved window heads upstairs."},
  {"photo":110,"drawing":[517,563,246,153],"label":"東求堂","x":72,"y":30,"note":"A small gable rises above the broad sweep of the roof. Look for the narrow veranda along the garden side."}
 ],
 12:[
  {"photo":111,"drawing":[773,575,246,129],"label":"大広間","x":30,"y":28,"note":"The audience hall faces the garden. A high triangular gable rises above a much lower line of eaves."},
  {"photo":12,"drawing":[1029,575,246,129],"label":"唐門","x":70,"y":71,"note":"Trace the wave of the central gable. The opening beneath it frames the approach to the palace."}
 ],
 15:[
  {"photo":15,"drawing":[5,802,246,188],"label":"大天守","x":30,"y":35,"note":"Narrow openings break up the dark walls. Compare them with the white plaster around the gables."},
  {"photo":112,"drawing":[261,793,246,206],"label":"月見櫓","x":72,"y":67,"note":"The red railing runs around the open corner. Compare the width of the openings with the narrow windows of the keep."}
 ],
 23:[
  {"photo":23,"drawing":[555,773,169,246],"label":"五重塔","x":72,"y":68,"note":"Follow the corners of the five roofs up to the metal spire. The lowest roof spreads well beyond the entrance."},
  {"photo":115,"drawing":[773,839,246,114],"label":"表書院","x":28,"y":29,"note":"The veranda stretches along the edge of the pond. This early photograph shows the gable projecting towards the garden."}
 ],
 51:[
  {"photo":51,"drawing":[1042,773,220,246],"label":"多宝塔","x":64,"y":26,"note":"The lower storey is square. Look between the roofs for the white curve where the tower changes shape."},
  {"photo":113,"drawing":[5,1060,246,184],"label":"本堂","x":33,"y":72,"note":"The floor projects out over the rocks. Look below the veranda for the frame of timber posts supporting it."}
 ],
 55:[
  {"photo":55,"drawing":[261,1083,246,137],"label":"飛雲閣","x":72,"y":68,"note":"The upper rooms sit off centre. Follow the changes in roof height from the water’s edge to the top floor."},
  {"photo":114,"drawing":[517,1085,246,134],"label":"御影堂","x":28,"y":30,"note":"Look along the row of posts supporting the eaves. The open gallery wraps around the corner of the hall."}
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
