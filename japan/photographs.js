'use strict';
// Each photograph is also the reference for the corresponding map drawing.
const photographs = {
  "1": {
    "url": "https://commons.wikimedia.org/wiki/File:Kiyomizu-dera,_Kyoto,_November_2016_-02.jpg",
    "author": "Martin Falbisoner",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The timber stage above the autumn maples",
    "width": 1280,
    "height": 845
  },
  "2": {
    "url": "https://commons.wikimedia.org/wiki/File:Phoenix_Hall_in_Byodo-in_Temple,_Ujirenge_Uji_city_2026.jpg",
    "author": "Tomio344456",
    "license": "CC0",
    "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
    "caption": "Phoenix Hall reflected in the pond",
    "width": 1280,
    "height": 720
  },
  "3": {
    "url": "https://commons.wikimedia.org/wiki/File:Horyu-ji08s3200.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "The Golden Hall and five-storey pagoda at Hōryū-ji",
    "width": 1280,
    "height": 853
  },
  "4": {
    "url": "https://commons.wikimedia.org/wiki/File:%E6%9D%B1%E5%A4%A7%E5%AF%BA_%E5%A4%A7%E4%BB%8F%E6%AE%BF%EF%BC%882024%E5%B9%B4%EF%BC%89.jpg",
    "author": "Mont Blank rich",
    "license": "CC0",
    "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
    "caption": "Tōdai-ji Great Buddha Hall",
    "width": 1280,
    "height": 960
  },
  "5": {
    "url": "https://commons.wikimedia.org/wiki/File:Himeji_castle_in_may_2015.jpg",
    "author": "Nikos Kitsakis",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The white keeps rising above the ramparts",
    "width": 1280,
    "height": 853
  },
  "6": {
    "url": "https://commons.wikimedia.org/wiki/File:Nikko_Toshogu_Yomeimon_Gate_2024.jpg",
    "author": "Jpatokal",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "Nikkō Tōshō-gū Yōmeimon Gate",
    "width": 1280,
    "height": 964
  },
  "7": {
    "url": "https://commons.wikimedia.org/wiki/File:Itsukushima_Honden_Haiden.jpg",
    "author": "scarletgreen",
    "license": "CC BY 2.0",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.0",
    "caption": "The sanctuary and its waterside corridor",
    "width": 1280,
    "height": 857
  },
  "8": {
    "url": "https://commons.wikimedia.org/wiki/File:Katsura_Rikyu_(3264799678).jpg",
    "author": "KimonBerlin",
    "license": "CC BY-SA 2.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/2.0",
    "caption": "The shoin buildings at Katsura Imperial Villa",
    "width": 1280,
    "height": 637
  },
  "9": {
    "url": "https://commons.wikimedia.org/wiki/File:This_building_used_to_shelter_the_Konjikido_(golden_hall)_from_wind_and_rain._The_konjikido_is_on_display_in_a_modern_building_(and_is_more_gilded_than_the_Golden_Pavilion),_but_you_can%27t_take_photos._(7340276826).jpg",
    "author": "KimonBerlin",
    "license": "CC BY-SA 2.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/2.0",
    "caption": "The old wooden shelter that once enclosed Chūson-ji’s Golden Hall",
    "width": 1280,
    "height": 853
  },
  "10": {
    "url": "https://commons.wikimedia.org/wiki/File:Sanjusangendo_2022.jpg",
    "author": "Akonnchiroll",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The long eaves seen from the corner of the hall",
    "width": 1280,
    "height": 826
  },
  "11": {
    "url": "https://commons.wikimedia.org/wiki/File:Ginkakuji_Kyoto03-r.jpg",
    "author": "Oilstreet",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "Ginkaku-ji Silver Pavilion",
    "width": 1280,
    "height": 853
  },
  "12": {
    "url": "https://commons.wikimedia.org/wiki/File:Karamon_Gate_of_Nijo_Castle.JPG",
    "author": "そらみみ (Soramimi)",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The Karamon gate of Ninomaru Palace at Nijō Castle",
    "width": 1280,
    "height": 960
  },
  "13": {
    "url": "https://commons.wikimedia.org/wiki/File:230128_Kamakura_Daibutsu_Japan01s3.jpg",
    "author": "663highland",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The bronze Buddha seated in the open air",
    "width": 1280,
    "height": 853
  },
  "14": {
    "url": "https://commons.wikimedia.org/wiki/File:Izumo-taisha11n4592.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "Crossed roof timbers above the enclosure",
    "width": 1280,
    "height": 852
  },
  "15": {
    "url": "https://commons.wikimedia.org/wiki/File:Matsumoto_Castle_1-1.jpg",
    "author": "柑橘類",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0",
    "caption": "Matsumoto Castle and its moat",
    "width": 1280,
    "height": 960
  },
  "16": {
    "url": "https://commons.wikimedia.org/wiki/File:Toji_-_Five-storied_Pagoda.JPG",
    "author": "Kakidai",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The five roofs of Tō-ji seen across the pond",
    "width": 969,
    "height": 1400
  },
  "17": {
    "url": "https://commons.wikimedia.org/wiki/File:Kare-sansui_zen_garden,_Ry%C5%8Dan-ji,_Kyoto_20190416_1.jpg",
    "author": "DXR",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The rock garden seen from Ryōan-ji’s abbot’s hall",
    "width": 1280,
    "height": 860
  },
  "18": {
    "url": "https://commons.wikimedia.org/wiki/File:Yakushi-ji,_totou.jpg",
    "author": "Saigen Jiro",
    "license": "CC0",
    "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
    "caption": "The East Pagoda’s three pairs of eaves",
    "width": 928,
    "height": 1400
  },
  "19": {
    "url": "https://commons.wikimedia.org/wiki/File:Toshodai-ji,_Golden_Hall_01.jpg",
    "author": "Naokijp",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The open colonnade of the Golden Hall",
    "width": 1280,
    "height": 960
  },
  "20": {
    "url": "https://commons.wikimedia.org/wiki/File:Haguro_pagoda.jpg",
    "author": "Mimissu",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The wooden pagoda among the cedars",
    "width": 937,
    "height": 1400
  },
  "21": {
    "url": "https://commons.wikimedia.org/wiki/File:TAIAN_in_MyokiAN_Kyoto.jpg",
    "author": "Culture Relics Foundation 文化財協会",
    "license": "Public domain",
    "licenseUrl": "https://creativecommons.org/publicdomain/mark/1.0/",
    "caption": "Tai-an at Myōki-an, in an archival photograph",
    "width": 1280,
    "height": 906
  },
  "22": {
    "url": "https://commons.wikimedia.org/wiki/File:Japan_Tottori_MitokuSan_Nageiredo_DSC01248.jpg",
    "author": "David Monniaux © 2003",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0/",
    "caption": "Nageire-dō beneath the cliff overhang",
    "width": 1280,
    "height": 898
  },
  "23": {
    "url": "https://commons.wikimedia.org/wiki/File:Daigoji_Kyoto02bs4200.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "Daigo-ji Five-Story Pagoda",
    "width": 933,
    "height": 1400
  },
  "24": {
    "url": "https://commons.wikimedia.org/wiki/File:Fushimiinari-taisha,_honden-2.jpg",
    "author": "Saigen Jiro",
    "license": "CC0",
    "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
    "caption": "Vermilion railings around the sanctuary",
    "width": 1280,
    "height": 850
  },
  "25": {
    "url": "https://commons.wikimedia.org/wiki/File:Enryakuji_Konponchudo04n4272.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "The central hall and corridor at Enryaku-ji",
    "width": 1280,
    "height": 853
  },
  "26": {
    "url": "https://commons.wikimedia.org/wiki/File:Shosin-shouso.jpg",
    "author": "あずきごはん",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The raised floor and log walls of the treasury",
    "width": 1280,
    "height": 890
  },
  "27": {
    "url": "https://commons.wikimedia.org/wiki/File:%E7%91%A0%E7%92%83%E5%85%89%E5%AF%BA%E4%BA%94%E9%87%8D%E5%A1%94_-_panoramio_(1).jpg",
    "author": "伊部リコ",
    "license": "CC BY 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by/3.0",
    "caption": "The five roofs seen from the approach",
    "width": 952,
    "height": 1274
  },
  "28": {
    "url": "https://commons.wikimedia.org/wiki/File:Inuyama_Castle_(1),_Kitakoken_Inuyama_Inuyama_City_2023.jpg",
    "author": "Tomio344456",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The keep above the cherry blossom",
    "width": 1280,
    "height": 853
  },
  "29": {
    "url": "https://commons.wikimedia.org/wiki/File:Taiyuin_Haiden.jpg",
    "author": "Marufish",
    "license": "CC BY-SA 2.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/2.0",
    "caption": "The worship hall of Taiyūin at Rinnō-ji",
    "width": 1280,
    "height": 851
  },
  "30": {
    "url": "https://commons.wikimedia.org/wiki/File:Zenkoji_Temple_Hondo.jpg",
    "author": "快速踊り子",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The gable of the main hall above the entrance",
    "width": 1280,
    "height": 959
  },
  "31": {
    "url": "https://commons.wikimedia.org/wiki/File:Ujigami-jinja,_honden.jpg",
    "author": "Saigen Jiro",
    "license": "CC0",
    "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
    "caption": "The sanctuary seen from the foot of the steps",
    "width": 1280,
    "height": 840
  },
  "32": {
    "url": "https://commons.wikimedia.org/wiki/File:Jodoji_Ono_Hyogo01n3200.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "The Amida Hall and its low tiled roof",
    "width": 1280,
    "height": 853
  },
  "33": {
    "url": "https://commons.wikimedia.org/wiki/File:Kinpusenji_Yoshino_Nara02n4272.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "The deep eaves above Zaō Hall’s entrance",
    "width": 1280,
    "height": 853
  },
  "34": {
    "url": "https://commons.wikimedia.org/wiki/File:Hokanji_Kyoto01n4272.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "Yasaka Pagoda above the roofs of the lane",
    "width": 933,
    "height": 1400
  },
  "35": {
    "url": "https://commons.wikimedia.org/wiki/File:Joruriji_Hondo.jpg",
    "author": "puffyjet",
    "license": "CC BY 2.0",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.0",
    "caption": "The long hall reflected in the garden pond",
    "width": 1280,
    "height": 857
  },
  "36": {
    "url": "https://commons.wikimedia.org/wiki/File:TofukujiSanmon.jpg",
    "author": "PlusMinus",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0/",
    "caption": "Three passages through the Sanmon gate",
    "width": 1280,
    "height": 773
  },
  "37": {
    "url": "https://commons.wikimedia.org/wiki/File:Joan_in_Urakuen,_Gomonsaki_Inuyama_Inuyama_City_2023.jpg",
    "author": "Tomio344456",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "Jo-an’s shaded entrance and lattice window",
    "width": 1280,
    "height": 853
  },
  "38": {
    "url": "https://commons.wikimedia.org/wiki/File:Sazaedou_Aidu_Japan01.jpg",
    "author": "Kounosu",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0",
    "caption": "The spiralling outer galleries of Sazaedō",
    "width": 1280,
    "height": 960
  },
  "39": {
    "url": "https://commons.wikimedia.org/wiki/File:Daisenryo_Kofun_from_balloon.jpg",
    "author": "Sakai Yayoi",
    "license": "CC0",
    "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
    "caption": "The keyhole-shaped mound and moats of Daisen Kofun",
    "width": 1280,
    "height": 853
  },
  "40": {
    "url": "https://commons.wikimedia.org/wiki/File:Hikone_Castle_November_2016_-02.jpg",
    "author": "Martin Falbisoner",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The overlapping gables of the keep",
    "width": 1280,
    "height": 853
  },
  "41": {
    "url": "https://commons.wikimedia.org/wiki/File:170216_Chionin_Kyoto_Japan01.JPG",
    "author": "663highland",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The broad stairs below Chion-in’s gate",
    "width": 1280,
    "height": 853
  },
  "42": {
    "url": "https://commons.wikimedia.org/wiki/File:231006_Kunozan_Tosho-gu_Shizuoka_Japan13s3.jpg",
    "author": "663highland",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The worship hall at Kunōzan Tōshō-gū",
    "width": 1280,
    "height": 853
  },
  "43": {
    "url": "https://commons.wikimedia.org/wiki/File:Ishibutai-kofun_Asuka_Nara_pref05n4592.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "Capstones resting on the chamber walls",
    "width": 1280,
    "height": 853
  },
  "44": {
    "url": "https://commons.wikimedia.org/wiki/File:Murouji,_tou-3.jpg",
    "author": "Saigen Jiro",
    "license": "CC0",
    "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
    "caption": "The pagoda and its fenced enclosure",
    "width": 931,
    "height": 1400
  },
  "45": {
    "url": "https://commons.wikimedia.org/wiki/File:251213_Nanzen-ji_Kyoto_Japan01s3.jpg",
    "author": "663highland",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The gate seen between autumn maples",
    "width": 1280,
    "height": 853
  },
  "46": {
    "url": "https://commons.wikimedia.org/wiki/File:Matsue_Castle_Keep_Tower_20230617.jpg",
    "author": "KishujiRapid",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The dark timber and white plaster of the keep",
    "width": 1280,
    "height": 960
  },
  "47": {
    "url": "https://commons.wikimedia.org/wiki/File:211030_Zuigan-ji_Matsushima_Miyagi_pref_Japan11s3.jpg",
    "author": "663highland",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The main hall across the courtyard",
    "width": 1280,
    "height": 766
  },
  "48": {
    "url": "https://commons.wikimedia.org/wiki/File:Daisen-in-1999-100.jpg",
    "author": "Bigjap",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0",
    "caption": "The south garden viewed from the abbot’s hall at Daisen-in",
    "width": 1280,
    "height": 817
  },
  "49": {
    "url": "https://commons.wikimedia.org/wiki/File:Kofukuji13s5s3200.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "The pagoda viewed from one corner",
    "width": 933,
    "height": 1400
  },
  "50": {
    "url": "https://commons.wikimedia.org/wiki/File:%E5%8D%83%E7%95%B3%E9%96%A3.JPG",
    "author": "Pistachio001",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0",
    "caption": "The open veranda of Senjōkaku",
    "width": 1280,
    "height": 960
  },
  "51": {
    "url": "https://commons.wikimedia.org/wiki/File:Ishiyamadera29n4272.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "Ishiyama-dera Tahōtō Pagoda",
    "width": 1280,
    "height": 853
  },
  "52": {
    "url": "https://commons.wikimedia.org/wiki/File:Murakami_House_(Nanto_City,_Toyama_Prefecture).jpg",
    "author": "小石川人晃",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The steep thatched gable of the Murakami house",
    "width": 1280,
    "height": 852
  },
  "53": {
    "url": "https://commons.wikimedia.org/wiki/File:%E5%AF%8C%E8%B2%B4%E5%AF%BA_%E5%A4%A7%E5%A0%82.JPG",
    "author": "JNN360",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The steps to the wooden doors of the Great Hall",
    "width": 1280,
    "height": 853
  },
  "54": {
    "url": "https://commons.wikimedia.org/wiki/File:Nakijin_Okinawa_Japan_Nakikjin-Castle-01.jpg",
    "author": "CEphoto, Uwe Aranas",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0",
    "caption": "The stone walls of Nakijin Castle",
    "width": 1280,
    "height": 720
  },
  "55": {
    "url": "https://commons.wikimedia.org/wiki/File:Nishi-Honganji,_Hiunkaku-2.jpg",
    "author": "Saigen Jiro",
    "license": "CC0",
    "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
    "caption": "Nishi Hongan-ji Flying Cloud Pavilion",
    "width": 1280,
    "height": 850
  },
  "56": {
    "url": "https://commons.wikimedia.org/wiki/File:Kibitsu_Jinja_10_cropped.jpg",
    "author": "Reggaeman, adapted by Urashimataro",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0/",
    "caption": "Paired gables along the sanctuary roof",
    "width": 1280,
    "height": 871
  },
  "57": {
    "url": "https://commons.wikimedia.org/wiki/File:Anrakuji_Hakkakusanjyuunotou_BessyoOnsen.jpg",
    "author": "Rsa",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0/",
    "caption": "The projecting eaves of the octagonal pagoda",
    "width": 979,
    "height": 1400
  },
  "58": {
    "url": "https://commons.wikimedia.org/wiki/File:Hakogike_house01.jpg",
    "author": "S kitahashi",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0/",
    "caption": "The farmhouse beneath a broad thatched roof",
    "width": 1280,
    "height": 960
  },
  "59": {
    "url": "https://commons.wikimedia.org/wiki/File:Shizutani_School,_koudou.jpg",
    "author": "Saigen Jiro",
    "license": "CC0",
    "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
    "caption": "The lecture hall and adjoining covered passage",
    "width": 1280,
    "height": 853
  },
  "60": {
    "url": "https://commons.wikimedia.org/wiki/File:Hasedera_Sakurai_Nara_pref57s5s3200.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "A striped curtain above the wooded slope",
    "width": 1280,
    "height": 853
  },
  "61": {
    "url": "https://commons.wikimedia.org/wiki/File:Iwashimizu_Hachimangu1.jpg",
    "author": "KENPEI",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0/",
    "caption": "The sanctuary precinct at Iwashimizu Hachimangū",
    "width": 1280,
    "height": 960
  },
  "62": {
    "url": "https://commons.wikimedia.org/wiki/File:Tamaudun05bs3200.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "The stone steps into the central chamber",
    "width": 1280,
    "height": 852
  },
  "63": {
    "url": "https://commons.wikimedia.org/wiki/File:Osakimachimangu.JPG",
    "author": "ジダネ",
    "license": "Public domain",
    "licenseUrl": "https://creativecommons.org/publicdomain/mark/1.0/",
    "caption": "The worship hall at Ōsaki Hachiman-gū",
    "width": 1280,
    "height": 960
  },
  "64": {
    "url": "https://commons.wikimedia.org/wiki/File:Sekisuiin_Kozanji_Kyoto_Kyoto06s5s4350.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "The veranda at Sekisui-in, Kōzan-ji",
    "width": 1280,
    "height": 853
  },
  "65": {
    "url": "https://commons.wikimedia.org/wiki/File:Seigantoji01.JPG",
    "author": "Kansai explorer",
    "license": "CC BY 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by/3.0",
    "caption": "The approach to the main hall on Mount Nachi",
    "width": 1280,
    "height": 960
  },
  "66": {
    "url": "https://commons.wikimedia.org/wiki/File:Shin-Yakushiji_2002.JPG",
    "author": "Dddeco at Japanese Wikipedia",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0/",
    "caption": "A stone lantern in front of the white walls",
    "width": 1024,
    "height": 768
  },
  "67": {
    "url": "https://commons.wikimedia.org/wiki/File:Kongosanmaiin_Tahoto.JPG",
    "author": "Reggaeman",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0",
    "caption": "The white dome between the pagoda’s two roofs",
    "width": 1280,
    "height": 850
  },
  "68": {
    "url": "https://commons.wikimedia.org/wiki/File:Sumiya_Kyoto_01.JPG",
    "author": "Miya.m",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0",
    "caption": "Sumiya’s latticework along the street",
    "width": 1280,
    "height": 853
  },
  "69": {
    "url": "https://commons.wikimedia.org/wiki/File:20100719_Dazaifu_Tenmangu_Shrine_3328.jpg",
    "author": "Jakub Hałun",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The curved porch and the roof behind it",
    "width": 1280,
    "height": 852
  },
  "70": {
    "url": "https://commons.wikimedia.org/wiki/File:Hokiji03ds1536.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "Three spreading roofs beneath a tall finial",
    "width": 933,
    "height": 1400
  },
  "71": {
    "url": "https://commons.wikimedia.org/wiki/File:Zuiryuji_Temple_2010-08-29_02.jpg",
    "author": "柑橘類",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0",
    "caption": "The Buddha Hall between rows of lanterns",
    "width": 1280,
    "height": 960
  },
  "72": {
    "url": "https://commons.wikimedia.org/wiki/File:Nagasaki_Meganebashi_M5257.jpg",
    "author": "Fg2",
    "license": "Public domain",
    "licenseUrl": "https://creativecommons.org/publicdomain/mark/1.0/",
    "caption": "The paired arches of Megane Bridge in Nagasaki",
    "width": 1280,
    "height": 978
  },
  "73": {
    "url": "https://commons.wikimedia.org/wiki/File:%E5%82%99%E4%B8%AD%E6%9D%BE%E5%B1%B1%E5%9F%8E%E5%A4%A9%E5%AE%88.jpg",
    "author": "高梁浩洋",
    "license": "CC0",
    "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
    "caption": "The small keep on its stone foundation",
    "width": 1280,
    "height": 960
  },
  "74": {
    "url": "https://commons.wikimedia.org/wiki/File:Kitano-tenmangu_Kyoto_Japan41s3s4592.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "Hanging lanterns along the sanctuary wall",
    "width": 1280,
    "height": 852
  },
  "75": {
    "url": "https://commons.wikimedia.org/wiki/File:Fujisanhong%C5%AB-sengen-taisha_honden.JPG",
    "author": "Saigen Jiro",
    "license": "CC0",
    "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
    "caption": "The upper sanctuary above the red fence",
    "width": 1280,
    "height": 851
  },
  "76": {
    "url": "https://commons.wikimedia.org/wiki/File:%E5%B4%87%E7%A6%8F%E5%AF%BA(%E9%95%B7%E5%B4%8E%E5%B8%82)_%E5%A4%A7%E9%9B%84%E5%AE%9D%E6%AE%BF.jpg",
    "author": "ほっきー",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The double eaves and red pillars of the hall",
    "width": 1280,
    "height": 960
  },
  "77": {
    "url": "https://commons.wikimedia.org/wiki/File:Shiramizu_amidadou.jpg",
    "author": "Wiiii at Japanese Wikipedia",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0/",
    "caption": "A five-coloured curtain beneath the flared roof",
    "width": 500,
    "height": 375
  },
  "78": {
    "url": "https://commons.wikimedia.org/wiki/File:Kochi_Castle08s3872.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "The keep seen from below the ramparts",
    "width": 1280,
    "height": 857
  },
  "79": {
    "url": "https://commons.wikimedia.org/wiki/File:Omiwa-jinja_haiden.JPG",
    "author": "Saigen Jiro",
    "license": "CC0",
    "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
    "caption": "The curved entrance canopy of the worship hall",
    "width": 1280,
    "height": 851
  },
  "80": {
    "url": "https://commons.wikimedia.org/wiki/File:Imanishike_Kashihara_JPN_001.jpg",
    "author": "ignis",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0/",
    "caption": "The plaster walls of the Imanishi residence",
    "width": 1280,
    "height": 852
  },
  "81": {
    "url": "https://commons.wikimedia.org/wiki/File:Ninnaji_Kyoto07n4500.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "The raised veranda of the Golden Hall",
    "width": 1280,
    "height": 853
  },
  "82": {
    "url": "https://commons.wikimedia.org/wiki/File:Koyasan_Fudodo.jpg",
    "author": "PekePON",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0",
    "caption": "The Fudō Hall seen from a corner of its enclosure",
    "width": 1280,
    "height": 960
  },
  "83": {
    "url": "https://commons.wikimedia.org/wiki/File:%E5%86%86%E8%A6%9A%E5%AF%BA%E8%88%8E%E5%88%A9%E6%AE%BF%EF%BC%88%E5%9B%BD%E5%AE%9D%EF%BC%89%E3%81%AE%E5%A4%96%E8%A6%B3.jpg",
    "author": "Tsuyoshi chiba",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
    "caption": "The upswept eaves of the Shariden",
    "width": 1280,
    "height": 854
  },
  "84": {
    "url": "https://commons.wikimedia.org/wiki/File:Menuma_Shouden_Kangi-in_201810a.jpg",
    "author": "tak1701d",
    "license": "CC BY 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by/3.0",
    "caption": "The red and gold porch of the Shōdendō",
    "width": 1280,
    "height": 960
  },
  "85": {
    "url": "https://commons.wikimedia.org/wiki/File:Aoi_Aso-jinja,_romon-1.jpg",
    "author": "Saigen Jiro",
    "license": "CC0",
    "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
    "caption": "The gate’s thatched roof and upper gallery",
    "width": 1280,
    "height": 845
  },
  "86": {
    "url": "https://commons.wikimedia.org/wiki/File:Negoroji03s3200.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "The broad white dome of the Great Pagoda",
    "width": 937,
    "height": 1400
  },
  "87": {
    "url": "https://commons.wikimedia.org/wiki/File:Hogonji00bs3872.jpg",
    "author": "663highland",
    "license": "CC BY 2.5",
    "licenseUrl": "https://creativecommons.org/licenses/by/2.5",
    "caption": "The Karamon gate at Hōgon-ji before restoration",
    "width": 1280,
    "height": 857
  }
};
