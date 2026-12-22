"""Reviewed settlement anchors, keyed by GeoNames ID in the source extracts."""

# Check the original longitude and latitude before applying a correction.
# A future extract may already have moved the place. Apply corrections
# after sampling so a move cannot displace neighbouring towns.
anchors = {
    # Kora also occurs at GeoNames 1266149. This position agrees with
    # sheet 47A10SE in the ISRO Shoreline Change Atlas.
    # https://vedas.sac.gov.in/content/vcms/atlas/slc/Shoreline_Change_Atlas_Vol-II.pdf#page=35
    1332495: ((72.7, 19.55), ('Kora', 72.7305, 19.5333)),

    # Village 7305060007 and the primary school in Batuatas Liwu.
    # https://openadmindata.org/id/districts/galesong-utara-7305060/
    1651870: ((119.3667, -5.25), ('Aeng Batu-batu', 119.385, -5.233)),
    # https://referensi.data.kemendikdasmen.go.id/tabs.php?npsn=40401018
    1637529: ((122.6667, -6.2), ('Batuatas Liwu', 122.6837, -6.2023)),

    # Badan Informasi Geospasial, Rupabumi Indonesia, layer/OBJECTID.
    # https://geoservices.big.go.id/rbi/rest/services/BASEMAP/Rupabumi_Indonesia/MapServer/
    # Use the named settlement or administrative seat. For Tanjungmanis,
    # Tanjung Aru and Muara Benangaq the village office locates the settlement.
    1627777: ((108.85, 0.45), ('Semudun', 108.9371, 0.4539)),  # 9/230831
    1625648: ((123.0164, -1.9281), ('Taduno', 123.0637, -1.9239)),  # 9/350892
    1645315: ((118.7333, -2.85), ('Dungkait', 118.7987, -2.854)),  # 9/356171
    1625671: ((123.0462, -1.8222), ('Tabulang', 123.0648, -1.8268)),  # 9/347881
    8423677: ((118.0645, 0.9011), ('Tanjungmanis', 118.0657, 0.9092)),  # 9/272846
    1624906: ((107.9667, -3.25), ('Tanjung Kelumpang', 107.9748, -3.2351)),  # 9/3096
    1627636: ((129.0667, -3.3667), ('Sepa', 129.1114, -3.3498)),  # 9/160617
    1622019: ((136.3342, -2.2645), ('Waren', 136.3795, -2.2408)),  # 6/25988
    1630522: ((109.8333, -1.1), ('Pulau Kumbang', 109.8419, -1.0781)),  # 9/239308
    1628927: ((139.9667, -8.1833), ('Domande', 139.9841, -8.1783)),  # 9/200044
    1651341: ((139.4333, -2.1667), ('Anus', 139.4425, -2.1881)),  # 9/186263
    1628112: ((102.4833, 1.25), ('Sekodi', 102.4529, 1.2994)),  # 9/73757
    1633511: ((120.5833, 0.5), ('Oya', 120.5888, 0.5183)),  # 9/378200
    8551002: ((116.5947, -2.1732), ('Tanjung Aru', 116.5844, -2.1738)),  # 9/261589
    8776434: ((103.6629, -1.5303), ('Talang Duku', 103.6623, -1.5377)),  # 9/116528
    1634881: ((103.6714, -1.4821), ('Muaro Jambi', 103.6588, -1.4805)),  # 9/144772
    1636192: ((114.7687, -3.0136), ('Marabahan', 114.7634, -2.9788)),  # 6/17078
    1899892: ((114.6604, -3.0715), ('Belawang', 114.6027, -3.1138)),  # 6/16964
    8647259: ((114.5667, -3.1973), ('Anjir Muara', 114.5389, -3.1911)),  # 9/244223
    8776432: ((103.6857, -1.4751), ('Kemingking Luar', 103.6877, -1.4726)),  # 9/144771
    # The Kapuas Timur seat is in Anjir Serapat Baru. Use the village centre
    # there, distinct from the other Anjir Serapat villages along the canal.
    # https://ppid.kemendagri.go.id/storage/dokumen/z55VCWT5jmmBd0Z5Cb8rfQTkO4ISjYvrOg3izBtu.pdf#page=29
    8647244: ((114.3845, -3.0391), ('Anjir Serapat', 114.4444, -3.0832)),  # 9/244739
    1637137: ((103.35, -1.5667), ('Lubuk Ruso', 103.3633, -1.5599)),  # 9/116518
    1639580: ((139.3667, -7.0833), ('Korombua', 139.3665, -7.0722)),  # 9/202195
    1649246: ((115.7667, -0.1333), ('Muara Benangaq', 115.7658, -0.1357)),  # 9/269722
}


def reviewed_place(geoname_id, row):
    if geoname_id not in anchors:
        return row
    original, replacement = anchors[geoname_id]
    if tuple(row[1:3]) != original:
        raise ValueError(f'Review changed GeoNames position for {geoname_id} ({row[0]})')
    return list(replacement)
