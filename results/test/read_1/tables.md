# France test split (269 chips): results of the single test read

**TEST READ (single read).** Training-free, validation-tuned. No test-split score informed any choice.

IoU > 0.5 strict. Masked and unmasked both shown. Directions: F1, P, R, SQ, BP, BR, BF, recall: 1 = perfect; OS, US: 0 = perfect (1 - overlap/area); count ratio 1 = right count. n chips = 269; n scored reference parcels = 28888 (a further 9114 frame-touching parcels are excluded).

## T1 headline

| Arm | F1 masked [95% CI] | F1 unmasked [95% CI] | TP | FP_masked | FP_unmasked | FN | n_void | n_pred_total |
|---|---|---|---|---|---|---|---|---|
| A6 [edge-limited (N)] | 0.2840 [0.2676, 0.3002] | 0.1988 [0.1846, 0.2122] | 6508 | 10437 | 30073 | 22380 | 19636 | 50144 |
| A1 | 0.1408 [0.1312, 0.1506] | 0.0958 [0.0879, 0.1035] | 3201 | 13382 | 34710 | 25687 | 21328 | 51333 |
| Amean | 0.1337 [0.1243, 0.1432] | 0.0797 [0.0725, 0.0871] | 2930 | 12012 | 41735 | 25958 | 29723 | 58930 |
| C6 [edge-limited (sigma_c); edge-limited (q_hi); baseline under-searched] | 0.3050 [0.2866, 0.3223] | 0.1802 [0.1642, 0.1957] | 7803 | 14484 | 49902 | 21085 | 35418 | 68648 |
| C6-LF | 0.1276 [0.1141, 0.1425] | 0.1074 [0.0964, 0.1190] | 2249 | 4119 | 10756 | 26639 | 6637 | 20299 |
| A6-LF | 0.2660 [0.2492, 0.2832] | 0.1996 [0.1856, 0.2128] | 5476 | 6807 | 20512 | 23412 | 13705 | 37520 |
| C6-LF-Esp | 0.2192 [0.2051, 0.2331] | 0.1550 [0.1439, 0.1659] | 4535 | 7961 | 25078 | 24353 | 17117 | 39053 |
| FG | 0.0249 [0.0224, 0.0275] | 0.0175 [0.0156, 0.0195] | 608 | 19281 | 39793 | 28280 | 20512 | 54474 |
| FS | 0.0001 [0.0001, 0.0001] | 0.0000 [0.0000, 0.0001] | 99 | 1749144 | 4232363 | 28789 | 2483219 | 4368353 |
| KM [span-limited (no k reaches <= 10 segments)] | 0.2406 [0.2242, 0.2564] | 0.1410 [0.1265, 0.1553] | 6550 | 19007 | 57470 | 22338 | 38463 | 80209 |
| GMM [span-limited (no k reaches <= 10 segments)] | 0.2574 [0.2424, 0.2723] | 0.1575 [0.1430, 0.1717] | 6905 | 17860 | 51888 | 21983 | 34028 | 74522 |
| KM-LF [edge-limited (k)] | 0.0297 [0.0256, 0.0341] | 0.0143 [0.0120, 0.0168] | 1010 | 38195 | 111693 | 27878 | 73498 | 122647 |
| GMM-LF [edge-limited (k)] | 0.0189 [0.0167, 0.0211] | 0.0064 [0.0054, 0.0074] | 6677 | 672306 | 2055919 | 22211 | 1383613 | 2140962 |
| SKW | 0.2829 [0.2669, 0.2984] | 0.1990 [0.1853, 0.2120] | 6506 | 10609 | 29986 | 22382 | 19377 | 50144 |
| B | 0.2833 [0.2663, 0.3004] | 0.2059 [0.1905, 0.2208] | 6546 | 10772 | 28161 | 22342 | 17389 | 48419 |
| E1 [extension cut by cost rule (E1 extension); edge-limited (sigma_c); edge-limited (q_hi); span-limited; control under-searched] | 0.1312 [0.1212, 0.1417] | 0.0948 [0.0871, 0.1026] | 2750 | 10283 | 26400 | 26138 | 16117 | 39047 |
| A6@base | 0.2818 [0.2660, 0.2971] | 0.1977 [0.1839, 0.2107] | 6421 | 10268 | 29663 | 22467 | 19395 | 49670 |
| C6@base | 0.2748 [0.2590, 0.2898] | 0.1577 [0.1437, 0.1714] | 7408 | 17610 | 57645 | 21480 | 40035 | 77818 |
| KM@base | 0.0359 [0.0314, 0.0404] | 0.0136 [0.0116, 0.0158] | 2164 | 89480 | 286935 | 26724 | 197455 | 310288 |
| GMM@base | 0.0307 [0.0270, 0.0345] | 0.0109 [0.0092, 0.0128] | 3742 | 211368 | 655492 | 25146 | 444124 | 694260 |

Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle): with six NDVI dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6–43.7%). No gate size bin (core pixels: small 20–49, medium 50–199, large ≥ 200) reaches a lower CI bound of 60% (54.3%, 59.1%, 55.4%), so this table supports no field-level claim in any size bin. Heavy under-segmentation is expected. The gate bins are not this table's XS/S/M/L bins.

Label-free rows (C6-LF, A6-LF, C6-LF-Esp, KM-LF, GMM-LF): label-free selection: parameters chosen by an internal criterion that reads no mask (C6-LF: fixed constants, no selection); the NDVI feature was chosen after the validation-label separability gate, and the grids were fixed by authors who knew label-derived field-size statistics.

## T2 field-level

| Arm | P_masked | P_unmasked | R | OS | US | SQ | count_ratio | OS_unweighted | US_unweighted |
|---|---|---|---|---|---|---|---|---|---|
| A6 [edge-limited (N)] | 0.3841 [0.3611, 0.4052] | 0.1779 [0.1604, 0.1952] | 0.2253 [0.2084, 0.2429] | 0.2744 [0.2627, 0.2872] | 0.8051 [0.7745, 0.8368] | 0.6836 [0.6787, 0.6883] | 0.5866 [0.5392, 0.6401] | 0.2028 [0.1950, 0.2106] | 0.6691 [0.6499, 0.6891] |
| A1 | 0.1930 [0.1777, 0.2077] | 0.0844 [0.0749, 0.0940] | 0.1108 [0.1016, 0.1208] | 0.3205 [0.3096, 0.3323] | 0.8845 [0.8706, 0.8975] | 0.6470 [0.6422, 0.6518] | 0.5740 [0.5210, 0.6356] | 0.2428 [0.2353, 0.2505] | 0.7545 [0.7401, 0.7685] |
| Amean | 0.1961 [0.1755, 0.2169] | 0.0656 [0.0573, 0.0746] | 0.1014 [0.0935, 0.1100] | 0.3004 [0.2895, 0.3123] | 0.8909 [0.8794, 0.9012] | 0.6446 [0.6400, 0.6492] | 0.5172 [0.4611, 0.5847] | 0.2257 [0.2189, 0.2329] | 0.7772 [0.7641, 0.7902] |
| C6 [edge-limited (sigma_c); edge-limited (q_hi); baseline under-searched] | 0.3501 [0.3200, 0.3799] | 0.1352 [0.1194, 0.1515] | 0.2701 [0.2506, 0.2891] | 0.2191 [0.2059, 0.2332] | 0.8314 [0.7986, 0.8645] | 0.6946 [0.6891, 0.7000] | 0.7715 [0.6973, 0.8590] | 0.1714 [0.1616, 0.1811] | 0.6335 [0.6131, 0.6554] |
| C6-LF | 0.3532 [0.3316, 0.3735] | 0.1729 [0.1553, 0.1902] | 0.0779 [0.0685, 0.0885] | 0.1541 [0.1443, 0.1650] | 0.9403 [0.9188, 0.9589] | 0.6947 [0.6890, 0.7004] | 0.2204 [0.1982, 0.2458] | 0.1106 [0.1048, 0.1161] | 0.8481 [0.8344, 0.8607] |
| A6-LF | 0.4458 [0.4218, 0.4678] | 0.2107 [0.1906, 0.2301] | 0.1896 [0.1747, 0.2056] | 0.2329 [0.2222, 0.2448] | 0.8704 [0.8372, 0.9032] | 0.6970 [0.6914, 0.7025] | 0.4252 [0.3917, 0.4626] | 0.1760 [0.1696, 0.1825] | 0.7205 [0.7028, 0.7382] |
| C6-LF-Esp | 0.3629 [0.3385, 0.3863] | 0.1531 [0.1370, 0.1696] | 0.1570 [0.1442, 0.1707] | 0.1899 [0.1789, 0.2016] | 0.9330 [0.8930, 0.9607] | 0.6883 [0.6825, 0.6939] | 0.4326 [0.3913, 0.4799] | 0.1425 [0.1343, 0.1505] | 0.7587 [0.7418, 0.7751] |
| FG | 0.0306 [0.0276, 0.0335] | 0.0150 [0.0131, 0.0170] | 0.0210 [0.0186, 0.0237] | 0.5298 [0.5156, 0.5444] | 0.7366 [0.7208, 0.7521] | 0.5624 [0.5583, 0.5666] | 0.6885 [0.6275, 0.7577] | 0.3282 [0.3143, 0.3420] | 0.7320 [0.7164, 0.7476] |
| FS | 0.0001 [0.0000, 0.0001] | 0.0000 [0.0000, 0.0000] | 0.0034 [0.0027, 0.0042] | 0.9746 [0.9724, 0.9767] | 0.0752 [0.0667, 0.0853] | 0.6507 [0.6273, 0.6741] | 60.5526 [54.3318, 68.0645] | 0.8943 [0.8844, 0.9022] | 0.0746 [0.0651, 0.0861] |
| KM [span-limited (no k reaches <= 10 segments)] | 0.2563 [0.2309, 0.2808] | 0.1023 [0.0887, 0.1167] | 0.2267 [0.2107, 0.2424] | 0.2774 [0.2631, 0.2930] | 0.7960 [0.7778, 0.8142] | 0.6659 [0.6604, 0.6713] | 0.8847 [0.7986, 0.9861] | 0.2234 [0.2148, 0.2320] | 0.6311 [0.6146, 0.6498] |
| GMM [span-limited (no k reaches <= 10 segments)] | 0.2788 [0.2564, 0.3001] | 0.1174 [0.1030, 0.1324] | 0.2390 [0.2224, 0.2557] | 0.2793 [0.2673, 0.2924] | 0.7896 [0.7590, 0.8176] | 0.6666 [0.6617, 0.6717] | 0.8573 [0.7826, 0.9425] | 0.2247 [0.2163, 0.2330] | 0.6247 [0.6066, 0.6444] |
| KM-LF [edge-limited (k)] | 0.0258 [0.0209, 0.0315] | 0.0090 [0.0073, 0.0109] | 0.0350 [0.0316, 0.0384] | 0.0879 [0.0797, 0.0969] | 0.9944 [0.9937, 0.9950] | 0.6762 [0.6677, 0.6845] | 1.3571 [1.1428, 1.6330] | 0.0971 [0.0886, 0.1061] | 0.9401 [0.9361, 0.9438] |
| GMM-LF [edge-limited (k)] | 0.0098 [0.0087, 0.0110] | 0.0032 [0.0028, 0.0038] | 0.2311 [0.2167, 0.2458] | 0.4124 [0.3986, 0.4272] | 0.7071 [0.6649, 0.7469] | 0.6556 [0.6512, 0.6602] | 23.5040 [20.9017, 26.6565] | 0.4172 [0.4033, 0.4301] | 0.4706 [0.4511, 0.4940] |
| SKW | 0.3801 [0.3576, 0.4007] | 0.1783 [0.1608, 0.1954] | 0.2252 [0.2086, 0.2426] | 0.2755 [0.2639, 0.2885] | 0.8096 [0.7766, 0.8444] | 0.6849 [0.6800, 0.6895] | 0.5925 [0.5446, 0.6464] | 0.2035 [0.1958, 0.2110] | 0.6688 [0.6498, 0.6885] |
| B | 0.3780 [0.3527, 0.4017] | 0.1886 [0.1688, 0.2083] | 0.2266 [0.2093, 0.2441] | 0.2137 [0.2003, 0.2280] | 0.8349 [0.8066, 0.8612] | 0.6875 [0.6820, 0.6931] | 0.5995 [0.5492, 0.6546] | 0.1656 [0.1557, 0.1749] | 0.6711 [0.6526, 0.6914] |
| E1 [extension cut by cost rule (E1 extension); edge-limited (sigma_c); edge-limited (q_hi); span-limited; control under-searched] | 0.2110 [0.1928, 0.2289] | 0.0943 [0.0838, 0.1053] | 0.0952 [0.0866, 0.1047] | 0.1992 [0.1878, 0.2119] | 0.9563 [0.9443, 0.9669] | 0.6471 [0.6417, 0.6524] | 0.4512 [0.4073, 0.5021] | 0.1648 [0.1560, 0.1730] | 0.7924 [0.7795, 0.8053] |
| A6@base | 0.3847 [0.3618, 0.4061] | 0.1779 [0.1605, 0.1952] | 0.2223 [0.2059, 0.2392] | 0.2719 [0.2604, 0.2842] | 0.8179 [0.7854, 0.8520] | 0.6880 [0.6828, 0.6930] | 0.5777 [0.5307, 0.6310] | 0.2014 [0.1940, 0.2089] | 0.6725 [0.6533, 0.6923] |
| C6@base | 0.2961 [0.2708, 0.3211] | 0.1139 [0.1005, 0.1277] | 0.2564 [0.2386, 0.2735] | 0.2524 [0.2388, 0.2663] | 0.8242 [0.7923, 0.8547] | 0.6835 [0.6784, 0.6887] | 0.8660 [0.7807, 0.9658] | 0.1928 [0.1824, 0.2033] | 0.6297 [0.6087, 0.6519] |
| KM@base | 0.0236 [0.0200, 0.0274] | 0.0075 [0.0063, 0.0088] | 0.0749 [0.0693, 0.0808] | 0.1514 [0.1406, 0.1631] | 0.9863 [0.9831, 0.9891] | 0.6712 [0.6641, 0.6782] | 3.1724 [2.7379, 3.7246] | 0.1607 [0.1498, 0.1708] | 0.8682 [0.8600, 0.8766] |
| GMM@base | 0.0174 [0.0151, 0.0198] | 0.0057 [0.0048, 0.0067] | 0.1295 [0.1200, 0.1394] | 0.2176 [0.2068, 0.2291] | 0.9748 [0.9659, 0.9810] | 0.6700 [0.6639, 0.6762] | 7.4463 [6.5747, 8.4994] | 0.2266 [0.2143, 0.2382] | 0.7700 [0.7572, 0.7832] |

OS, US: 0 = perfect; formula 1 - overlap/area. SQ is never shown without TP/FP/FN.

Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle): with six NDVI dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6–43.7%). No gate size bin (core pixels: small 20–49, medium 50–199, large ≥ 200) reaches a lower CI bound of 60% (54.3%, 59.1%, 55.4%), so this table supports no field-level claim in any size bin. Heavy under-segmentation is expected. The gate bins are not this table's XS/S/M/L bins.

Label-free rows (C6-LF, A6-LF, C6-LF-Esp, KM-LF, GMM-LF): label-free selection: parameters chosen by an internal criterion that reads no mask (C6-LF: fixed constants, no selection); the NDVI feature was chosen after the validation-label separability gate, and the grids were fixed by authors who knew label-derived field-size statistics.

## T3 pixel-level boundary, d = 2 px

| Arm | BP masked | BP unmasked | BR | BF |
|---|---|---|---|---|
| A6 [edge-limited (N)] | 0.7994 [0.7696, 0.8262] | 0.4431 [0.4075, 0.4785] | 0.8469 [0.8391, 0.8545] | 0.8225 [0.8055, 0.8371] |
| A1 | 0.7539 [0.7256, 0.7797] | 0.4335 [0.3999, 0.4665] | 0.8050 [0.7977, 0.8120] | 0.7786 [0.7624, 0.7926] |
| Amean | 0.7429 [0.7102, 0.7724] | 0.3882 [0.3557, 0.4205] | 0.7640 [0.7559, 0.7723] | 0.7533 [0.7359, 0.7687] |
| C6 [edge-limited (sigma_c); edge-limited (q_hi); baseline under-searched] | 0.8407 [0.8111, 0.8669] | 0.4694 [0.4325, 0.5055] | 0.7460 [0.7324, 0.7584] | 0.7905 [0.7746, 0.8044] |
| C6-LF | 0.8600 [0.8347, 0.8819] | 0.4991 [0.4623, 0.5350] | 0.4917 [0.4763, 0.5071] | 0.6257 [0.6110, 0.6398] |
| A6-LF | 0.8173 [0.7882, 0.8432] | 0.4627 [0.4262, 0.4985] | 0.7942 [0.7841, 0.8040] | 0.8056 [0.7894, 0.8197] |
| C6-LF-Esp | 0.8525 [0.8277, 0.8745] | 0.5061 [0.4688, 0.5420] | 0.6164 [0.6015, 0.6307] | 0.7155 [0.7020, 0.7279] |
| FG | 0.5872 [0.5641, 0.6092] | 0.3240 [0.2979, 0.3498] | 0.4756 [0.4674, 0.4834] | 0.5256 [0.5130, 0.5373] |
| FS | 0.5770 [0.5540, 0.5995] | 0.3025 [0.2773, 0.3275] | 1.0000 [1.0000, 1.0000] | 0.7318 [0.7130, 0.7496] |
| KM [span-limited (no k reaches <= 10 segments)] | 0.7648 [0.7336, 0.7932] | 0.4037 [0.3687, 0.4387] | 0.7940 [0.7888, 0.7989] | 0.7792 [0.7621, 0.7943] |
| GMM [span-limited (no k reaches <= 10 segments)] | 0.7837 [0.7562, 0.8084] | 0.4297 [0.3942, 0.4646] | 0.7979 [0.7909, 0.8047] | 0.7907 [0.7754, 0.8043] |
| KM-LF [edge-limited (k)] | 0.7654 [0.7233, 0.8038] | 0.4071 [0.3702, 0.4455] | 0.5380 [0.5183, 0.5572] | 0.6319 [0.6121, 0.6503] |
| GMM-LF [edge-limited (k)] | 0.7222 [0.6900, 0.7518] | 0.3530 [0.3210, 0.3857] | 0.9728 [0.9701, 0.9753] | 0.8290 [0.8073, 0.8483] |
| SKW | 0.7986 [0.7690, 0.8253] | 0.4435 [0.4077, 0.4788] | 0.8478 [0.8402, 0.8552] | 0.8225 [0.8055, 0.8372] |
| B | 0.8438 [0.8163, 0.8682] | 0.5049 [0.4676, 0.5410] | 0.7040 [0.6913, 0.7155] | 0.7676 [0.7527, 0.7807] |
| E1 [extension cut by cost rule (E1 extension); edge-limited (sigma_c); edge-limited (q_hi); span-limited; control under-searched] | 0.8170 [0.7881, 0.8425] | 0.4938 [0.4577, 0.5288] | 0.5148 [0.5036, 0.5259] | 0.6316 [0.6191, 0.6430] |
| A6@base | 0.8024 [0.7730, 0.8288] | 0.4479 [0.4121, 0.4831] | 0.8377 [0.8290, 0.8459] | 0.8197 [0.8029, 0.8342] |
| C6@base | 0.8290 [0.8021, 0.8534] | 0.4695 [0.4338, 0.5045] | 0.7484 [0.7350, 0.7609] | 0.7866 [0.7720, 0.7997] |
| KM@base | 0.7546 [0.7130, 0.7925] | 0.3841 [0.3482, 0.4217] | 0.7375 [0.7214, 0.7520] | 0.7459 [0.7240, 0.7655] |
| GMM@base | 0.7529 [0.7201, 0.7830] | 0.3760 [0.3412, 0.4121] | 0.8636 [0.8519, 0.8743] | 0.8044 [0.7843, 0.8223] |
| PIXEL (one segment per pixel; degenerate reference, not an arm) | 0.5757 [0.5528, 0.5982] | 0.3017 [0.2767, 0.3267] | 1.0000 [1.0000, 1.0000] | 0.7307 [0.7120, 0.7486] |
| ONE (one segment per chip; degenerate reference, not an arm) | nan [nan, nan] (n_nan 10000) | nan [nan, nan] (n_nan 10000) | 0.0000 [0.0000, 0.0000] | nan [nan, nan] (n_nan 10000) |

Label-free rows (C6-LF, A6-LF, C6-LF-Esp, KM-LF, GMM-LF): label-free selection: parameters chosen by an internal criterion that reads no mask (C6-LF: fixed constants, no selection); the NDVI feature was chosen after the validation-label separability gate, and the grids were fixed by authors who knew label-derived field-size statistics.

## T3 pixel-level boundary, d = 1 px

| Arm | BP masked | BP unmasked | BR | BF |
|---|---|---|---|---|
| A6 [edge-limited (N)] | 0.6737 [0.6444, 0.7004] | 0.3587 [0.3284, 0.3889] | 0.7113 [0.7016, 0.7208] | 0.6920 [0.6745, 0.7073] |
| A1 | 0.6182 [0.5915, 0.6429] | 0.3418 [0.3139, 0.3691] | 0.6362 [0.6278, 0.6443] | 0.6270 [0.6116, 0.6406] |
| Amean | 0.6055 [0.5747, 0.6341] | 0.3022 [0.2757, 0.3290] | 0.5825 [0.5738, 0.5916] | 0.5938 [0.5776, 0.6084] |
| C6 [edge-limited (sigma_c); edge-limited (q_hi); baseline under-searched] | 0.7506 [0.7190, 0.7787] | 0.3994 [0.3663, 0.4322] | 0.5973 [0.5840, 0.6098] | 0.6653 [0.6494, 0.6798] |
| C6-LF | 0.7550 [0.7284, 0.7783] | 0.4170 [0.3847, 0.4487] | 0.3660 [0.3526, 0.3798] | 0.4930 [0.4786, 0.5071] |
| A6-LF | 0.7008 [0.6714, 0.7272] | 0.3807 [0.3490, 0.4123] | 0.6403 [0.6290, 0.6515] | 0.6692 [0.6527, 0.6838] |
| C6-LF-Esp | 0.7409 [0.7151, 0.7641] | 0.4222 [0.3895, 0.4543] | 0.4728 [0.4600, 0.4856] | 0.5772 [0.5641, 0.5896] |
| FG | 0.4177 [0.3988, 0.4360] | 0.2262 [0.2072, 0.2448] | 0.3033 [0.2976, 0.3088] | 0.3514 [0.3420, 0.3601] |
| FS | 0.4103 [0.3915, 0.4290] | 0.2103 [0.1923, 0.2285] | 1.0000 [1.0000, 1.0000] | 0.5818 [0.5627, 0.6004] |
| KM [span-limited (no k reaches <= 10 segments)] | 0.6403 [0.6096, 0.6687] | 0.3251 [0.2954, 0.3552] | 0.6321 [0.6252, 0.6387] | 0.6362 [0.6192, 0.6513] |
| GMM [span-limited (no k reaches <= 10 segments)] | 0.6521 [0.6252, 0.6768] | 0.3441 [0.3142, 0.3738] | 0.6377 [0.6296, 0.6458] | 0.6448 [0.6295, 0.6582] |
| KM-LF [edge-limited (k)] | 0.6430 [0.6012, 0.6818] | 0.3254 [0.2942, 0.3579] | 0.4210 [0.4048, 0.4367] | 0.5089 [0.4910, 0.5253] |
| GMM-LF [edge-limited (k)] | 0.5748 [0.5450, 0.6028] | 0.2697 [0.2442, 0.2958] | 0.9310 [0.9267, 0.9350] | 0.7108 [0.6876, 0.7318] |
| SKW | 0.6730 [0.6438, 0.6996] | 0.3592 [0.3288, 0.3894] | 0.7124 [0.7028, 0.7218] | 0.6921 [0.6746, 0.7074] |
| B | 0.7510 [0.7216, 0.7772] | 0.4289 [0.3952, 0.4618] | 0.5540 [0.5413, 0.5660] | 0.6376 [0.6222, 0.6513] |
| E1 [extension cut by cost rule (E1 extension); edge-limited (sigma_c); edge-limited (q_hi); span-limited; control under-searched] | 0.6858 [0.6571, 0.7113] | 0.3948 [0.3644, 0.4241] | 0.3763 [0.3667, 0.3858] | 0.4859 [0.4745, 0.4966] |
| A6@base | 0.6792 [0.6498, 0.7058] | 0.3636 [0.3329, 0.3939] | 0.6967 [0.6861, 0.7071] | 0.6878 [0.6704, 0.7032] |
| C6@base | 0.7284 [0.7000, 0.7541] | 0.3947 [0.3631, 0.4262] | 0.5982 [0.5853, 0.6104] | 0.6569 [0.6421, 0.6704] |
| KM@base | 0.6287 [0.5880, 0.6665] | 0.3054 [0.2751, 0.3369] | 0.6108 [0.5957, 0.6245] | 0.6196 [0.5982, 0.6390] |
| GMM@base | 0.6178 [0.5862, 0.6468] | 0.2952 [0.2666, 0.3249] | 0.7589 [0.7458, 0.7710] | 0.6811 [0.6603, 0.6996] |
| PIXEL (one segment per pixel; degenerate reference, not an arm) | 0.4083 [0.3896, 0.4270] | 0.2093 [0.1914, 0.2274] | 1.0000 [1.0000, 1.0000] | 0.5799 [0.5607, 0.5985] |
| ONE (one segment per chip; degenerate reference, not an arm) | nan [nan, nan] (n_nan 10000) | nan [nan, nan] (n_nan 10000) | 0.0000 [0.0000, 0.0000] | nan [nan, nan] (n_nan 10000) |

Label-free rows (C6-LF, A6-LF, C6-LF-Esp, KM-LF, GMM-LF): label-free selection: parameters chosen by an internal criterion that reads no mask (C6-LF: fixed constants, no selection); the NDVI feature was chosen after the validation-label separability gate, and the grids were fixed by authors who knew label-derived field-size statistics.

## T3 pixel-level boundary, d = 3 px

| Arm | BP masked | BP unmasked | BR | BF |
|---|---|---|---|---|
| A6 [edge-limited (N)] | 0.8539 [0.8263, 0.8785] | 0.4933 [0.4556, 0.5306] | 0.9159 [0.9105, 0.9211] | 0.8838 [0.8683, 0.8971] |
| A1 | 0.8268 [0.7996, 0.8513] | 0.4964 [0.4597, 0.5324] | 0.8916 [0.8854, 0.8973] | 0.8580 [0.8424, 0.8715] |
| Amean | 0.8196 [0.7886, 0.8477] | 0.4507 [0.4149, 0.4864] | 0.8614 [0.8549, 0.8679] | 0.8400 [0.8231, 0.8547] |
| C6 [edge-limited (sigma_c); edge-limited (q_hi); baseline under-searched] | 0.8779 [0.8511, 0.9016] | 0.5128 [0.4747, 0.5501] | 0.8301 [0.8179, 0.8412] | 0.8533 [0.8386, 0.8662] |
| C6-LF | 0.8976 [0.8749, 0.9174] | 0.5442 [0.5055, 0.5813] | 0.5879 [0.5728, 0.6028] | 0.7105 [0.6969, 0.7232] |
| A6-LF | 0.8675 [0.8406, 0.8911] | 0.5120 [0.4736, 0.5495] | 0.8754 [0.8674, 0.8828] | 0.8714 [0.8564, 0.8843] |
| C6-LF-Esp | 0.8939 [0.8715, 0.9137] | 0.5515 [0.5131, 0.5884] | 0.7123 [0.6974, 0.7261] | 0.7928 [0.7801, 0.8045] |
| FG | 0.7172 [0.6934, 0.7395] | 0.4113 [0.3795, 0.4424] | 0.6223 [0.6127, 0.6315] | 0.6664 [0.6526, 0.6793] |
| FS | 0.7062 [0.6822, 0.7293] | 0.3850 [0.3543, 0.4153] | 1.0000 [1.0000, 1.0000] | 0.8278 [0.8110, 0.8434] |
| KM [span-limited (no k reaches <= 10 segments)] | 0.8298 [0.8005, 0.8564] | 0.4563 [0.4187, 0.4940] | 0.8835 [0.8794, 0.8872] | 0.8558 [0.8397, 0.8700] |
| GMM [span-limited (no k reaches <= 10 segments)] | 0.8480 [0.8222, 0.8710] | 0.4841 [0.4460, 0.5215] | 0.8859 [0.8804, 0.8909] | 0.8665 [0.8520, 0.8792] |
| KM-LF [edge-limited (k)] | 0.8304 [0.7907, 0.8658] | 0.4652 [0.4253, 0.5069] | 0.6280 [0.6060, 0.6490] | 0.7152 [0.6949, 0.7341] |
| GMM-LF [edge-limited (k)] | 0.8064 [0.7752, 0.8347] | 0.4139 [0.3781, 0.4505] | 0.9875 [0.9858, 0.9891] | 0.8878 [0.8684, 0.9049] |
| SKW | 0.8535 [0.8259, 0.8781] | 0.4937 [0.4558, 0.5309] | 0.9165 [0.9113, 0.9215] | 0.8839 [0.8683, 0.8972] |
| B | 0.8838 [0.8589, 0.9058] | 0.5509 [0.5124, 0.5882] | 0.7995 [0.7878, 0.8097] | 0.8395 [0.8255, 0.8516] |
| E1 [extension cut by cost rule (E1 extension); edge-limited (sigma_c); edge-limited (q_hi); span-limited; control under-searched] | 0.8740 [0.8473, 0.8977] | 0.5536 [0.5151, 0.5910] | 0.6192 [0.6071, 0.6309] | 0.7249 [0.7123, 0.7362] |
| A6@base | 0.8580 [0.8306, 0.8822] | 0.4996 [0.4618, 0.5367] | 0.9089 [0.9026, 0.9147] | 0.8827 [0.8673, 0.8959] |
| C6@base | 0.8716 [0.8470, 0.8938] | 0.5155 [0.4784, 0.5519] | 0.8328 [0.8208, 0.8438] | 0.8518 [0.8383, 0.8638] |
| KM@base | 0.8224 [0.7828, 0.8578] | 0.4404 [0.4012, 0.4812] | 0.8172 [0.8015, 0.8313] | 0.8197 [0.7987, 0.8386] |
| GMM@base | 0.8260 [0.7949, 0.8545] | 0.4330 [0.3947, 0.4725] | 0.9176 [0.9080, 0.9264] | 0.8694 [0.8508, 0.8857] |
| PIXEL (one segment per pixel; degenerate reference, not an arm) | 0.7054 [0.6813, 0.7285] | 0.3844 [0.3538, 0.4147] | 1.0000 [1.0000, 1.0000] | 0.8272 [0.8104, 0.8429] |
| ONE (one segment per chip; degenerate reference, not an arm) | nan [nan, nan] (n_nan 10000) | nan [nan, nan] (n_nan 10000) | 0.0000 [0.0000, 0.0000] | nan [nan, nan] (n_nan 10000) |

Label-free rows (C6-LF, A6-LF, C6-LF-Esp, KM-LF, GMM-LF): label-free selection: parameters chosen by an internal criterion that reads no mask (C6-LF: fixed constants, no selection); the NDVI feature was chosen after the validation-label separability gate, and the grids were fixed by authors who knew label-derived field-size statistics.

Boundary tolerance d in pixels, <= d; 1 px = 10 m; 1 = perfect. d = 2 is primary.

## T5 recall per size bin

| Arm | XS (n_b = 10072) | S (n_b = 11715) | M (n_b = 6539) | L (n_b = 562) |
|---|---|---|---|---|
| A6 [edge-limited (N)] | 0.0197 [0.0155, 0.0239] | 0.2376 [0.2224, 0.2526] | 0.4970 [0.4766, 0.5169] | 0.4911 [0.4372, 0.5427] |
| A1 | 0.0163 [0.0134, 0.0193] | 0.1134 [0.1045, 0.1224] | 0.2377 [0.2227, 0.2523] | 0.2758 [0.2302, 0.3228] |
| Amean | 0.0155 [0.0120, 0.0192] | 0.1014 [0.0941, 0.1092] | 0.2181 [0.2043, 0.2325] | 0.2847 [0.2382, 0.3333] |
| C6 [edge-limited (sigma_c); edge-limited (q_hi); baseline under-searched] | 0.0433 [0.0354, 0.0510] | 0.3309 [0.3135, 0.3479] | 0.4901 [0.4679, 0.5127] | 0.5089 [0.4552, 0.5606] |
| C6-LF | 0.0001 [0.0000, 0.0003] | 0.0386 [0.0345, 0.0430] | 0.2372 [0.2200, 0.2543] | 0.4359 [0.3839, 0.4876] |
| A6-LF | 0.0154 [0.0120, 0.0189] | 0.1883 [0.1743, 0.2019] | 0.4326 [0.4125, 0.4530] | 0.5089 [0.4519, 0.5633] |
| C6-LF-Esp | 0.0187 [0.0141, 0.0235] | 0.1625 [0.1521, 0.1729] | 0.3343 [0.3148, 0.3538] | 0.4573 [0.4015, 0.5101] |
| FG | 0.0000 [0.0000, 0.0000] | 0.0116 [0.0090, 0.0143] | 0.0722 [0.0656, 0.0789] | 0.0000 [0.0000, 0.0000] |
| FS | 0.0098 [0.0078, 0.0120] | 0.0000 [0.0000, 0.0000] | 0.0000 [0.0000, 0.0000] | 0.0000 [0.0000, 0.0000] |
| KM [span-limited (no k reaches <= 10 segments)] | 0.0148 [0.0113, 0.0187] | 0.2872 [0.2729, 0.3012] | 0.4235 [0.4055, 0.4409] | 0.4751 [0.4226, 0.5272] |
| GMM [span-limited (no k reaches <= 10 segments)] | 0.0154 [0.0122, 0.0189] | 0.2965 [0.2801, 0.3119] | 0.4548 [0.4349, 0.4751] | 0.5391 [0.4812, 0.5949] |
| KM-LF [edge-limited (k)] | 0.0127 [0.0101, 0.0154] | 0.0424 [0.0376, 0.0473] | 0.0517 [0.0450, 0.0583] | 0.0836 [0.0613, 0.1071] |
| GMM-LF [edge-limited (k)] | 0.0735 [0.0618, 0.0854] | 0.2578 [0.2418, 0.2731] | 0.4036 [0.3834, 0.4238] | 0.4947 [0.4361, 0.5510] |
| SKW | 0.0202 [0.0159, 0.0246] | 0.2364 [0.2220, 0.2507] | 0.4990 [0.4783, 0.5196] | 0.4804 [0.4261, 0.5325] |
| B | 0.0164 [0.0125, 0.0203] | 0.2592 [0.2428, 0.2751] | 0.4664 [0.4447, 0.4877] | 0.5231 [0.4709, 0.5719] |
| E1 [extension cut by cost rule (E1 extension); edge-limited (sigma_c); edge-limited (q_hi); span-limited; control under-searched] | 0.0038 [0.0025, 0.0051] | 0.0988 [0.0914, 0.1072] | 0.2162 [0.2028, 0.2305] | 0.2509 [0.2054, 0.2967] |
| A6@base | 0.0228 [0.0184, 0.0274] | 0.2376 [0.2229, 0.2517] | 0.4807 [0.4602, 0.5007] | 0.4715 [0.4189, 0.5231] |
| C6@base | 0.0459 [0.0374, 0.0544] | 0.3125 [0.2963, 0.3281] | 0.4609 [0.4397, 0.4814] | 0.4822 [0.4344, 0.5281] |
| KM@base | 0.0258 [0.0211, 0.0306] | 0.0883 [0.0808, 0.0960] | 0.1196 [0.1103, 0.1290] | 0.1548 [0.1204, 0.1905] |
| GMM@base | 0.0429 [0.0353, 0.0511] | 0.1471 [0.1339, 0.1599] | 0.2147 [0.1980, 0.2322] | 0.3256 [0.2798, 0.3737] |

Bins by the parcel's full area: XS < 50 px, S 50-199, M 200-999, L >= 1000. Scored parcels only.

Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle): with six NDVI dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6–43.7%). No gate size bin (core pixels: small 20–49, medium 50–199, large ≥ 200) reaches a lower CI bound of 60% (54.3%, 59.1%, 55.4%), so this table supports no field-level claim in any size bin. Heavy under-segmentation is expected. The gate bins are not this table's XS/S/M/L bins.

Label-free rows (C6-LF, A6-LF, C6-LF-Esp, KM-LF, GMM-LF): label-free selection: parameters chosen by an internal criterion that reads no mask (C6-LF: fixed constants, no selection); the NDVI feature was chosen after the validation-label separability gate, and the grids were fixed by authors who knew label-derived field-size statistics.

## T4 contrasts: H1: four computations; the declared verdict is the least favourable of the four

| Computation | Delta F1 [95% CI] | outcome |
|---|---|---|
| tile_masked | 0.1432 [0.1320, 0.1540] | SUPPORTED |
| tile_unmasked | 0.1030 [0.0941, 0.1114] | SUPPORTED |
| block_masked | 0.1432 [0.1313, 0.1540] | SUPPORTED |
| block_unmasked | 0.1030 [0.0926, 0.1125] | SUPPORTED |

verdict: SUPPORTED; clusters 250 (largest 6). A6: 444 configs over 3 free axes (N, m0, tau); A1: 1998 configs over 4 free axes (month, N, m0, tau) Flags: A6: edge-limited (N).

### Holm family S

Holm family S: A6 - Amean, Amean - A1, A6 - C6, masked object F1. The Amean row, and with it A6 - Amean and Amean - A1, was cut (week spec) and restored (this spec) after reading the validation-label separability gate (R12). 'Indistinguishable' never means 'equal'. Any reading uses the contrast less favourable to A6.

| Contrast | masked [95% CI] | masked [1 - 0.05/3 CI] | p_raw | p_holm | unmasked [95% CI] | unmasked [1 - 0.05/3 CI] | p_holm (unmasked) | budget |
|---|---|---|---|---|---|---|---|---|
| A6 - Amean | 0.1503 [0.1400, 0.1604] | [0.1377, 0.1627] | < 0.0001 | < 0.0001 | 0.1191 [0.1107, 0.1270] | [0.1088, 0.1287] | < 0.0001 | A6: 444 configs over 3 free axes (N, m0, tau); Amean: 333 configs over 3 free axes (N, m0, tau) Flags: A6: edge-limited (N). |
| Amean - A1 | -0.0071 [-0.0149, 0.0008] | [-0.0170, 0.0025] | 0.0788 | 0.0788 | -0.0162 [-0.0214, -0.0109] | [-0.0226, -0.0099] | < 0.0001 | Amean: 333 configs over 3 free axes (N, m0, tau); A1: 1998 configs over 4 free axes (month, N, m0, tau) |
| A6 - C6 | -0.0210 [-0.0319, -0.0095] | [-0.0341, -0.0069] | 0.0006 | 0.0012 | 0.0186 [0.0103, 0.0270] | [0.0084, 0.0289] | 0.0002 | A6: 444 configs over 3 free axes (N, m0, tau); C6: 1008 configs over 4 free axes (sigma_c, q_hi, sigma_g, k) A6 also got design work that C6 did not (the m0/r compactness scaling and the sqrt(D) feature divisor). Flags: A6: edge-limited (N); C6: edge-limited (sigma_c); C6: edge-limited (q_hi); C6: baseline under-searched; C6: baseline under-searched. |

### Descriptive contrasts

descriptive, no multiplicity correction

| Contrast | masked [95% CI] | unmasked [95% CI] | budget | like-for-like caption |
|---|---|---|---|---|
| A6@base - A6-LF | 0.0158 [0.0096, 0.0215] | -0.0019 [-0.0069, 0.0028] | A6@base: 333 configs over 3 free axes (N, m0, tau); A6-LF: 333 configs over 3 free axes (N, m0, tau) | like-for-like: both sides searched the same configurations, one with labels and one without |
| A6 - A6-LF | 0.0180 [0.0121, 0.0233] | -0.0008 [-0.0056, 0.0037] | A6: 444 configs over 3 free axes (N, m0, tau); A6-LF: 333 configs over 3 free axes (N, m0, tau) Flags: A6: edge-limited (N). | includes the label-triggered extension |
| C6@base - C6-LF-Esp | 0.0557 [0.0444, 0.0665] | 0.0027 [-0.0056, 0.0108] | C6@base: 378 configs over 4 free axes (sigma_c, q_hi, sigma_g, k); C6-LF-Esp: 378 configs over 4 free axes (sigma_c, q_hi, sigma_g, k) | like-for-like: both sides searched the same configurations, one with labels and one without |
| C6 - C6-LF-Esp | 0.0858 [0.0737, 0.0972] | 0.0252 [0.0158, 0.0345] | C6: 1008 configs over 4 free axes (sigma_c, q_hi, sigma_g, k); C6-LF-Esp: 378 configs over 4 free axes (sigma_c, q_hi, sigma_g, k) Flags: C6: edge-limited (sigma_c); C6: edge-limited (q_hi); C6: baseline under-searched; C6: baseline under-searched. | includes the label-triggered extension |
| A6-LF - C6-LF-Esp | 0.0468 [0.0366, 0.0572] | 0.0445 [0.0367, 0.0525] | A6-LF: 333 configs over 3 free axes (N, m0, tau); C6-LF-Esp: 378 configs over 4 free axes (sigma_c, q_hi, sigma_g, k) A6 also got design work that C6 did not (the m0/r compactness scaling and the sqrt(D) feature divisor). |  |
| A6-LF - C6-LF | 0.1384 [0.1265, 0.1501] | 0.0922 [0.0810, 0.1030] | A6-LF: 333 configs over 3 free axes (N, m0, tau); C6-LF: 0 configs over 0 free axes () A6 also got design work that C6 did not (the m0/r compactness scaling and the sqrt(D) feature divisor). |  |
| A6 - FG | 0.2591 [0.2439, 0.2741] | 0.1813 [0.1683, 0.1936] | A6: 444 configs over 3 free axes (N, m0, tau); FG: 0 configs over 0 free axes () Flags: A6: edge-limited (N). |  |
| A6 - FS | 0.2839 [0.2675, 0.3001] | 0.1988 [0.1846, 0.2122] | A6: 444 configs over 3 free axes (N, m0, tau); FS: 0 configs over 0 free axes () Flags: A6: edge-limited (N). |  |
| A6 - KM | 0.0434 [0.0340, 0.0536] | 0.0578 [0.0511, 0.0647] | A6: 444 configs over 3 free axes (N, m0, tau); KM: 91 configs over 2 free axes (k, a) Flags: A6: edge-limited (N); KM: span-limited (no k reaches <= 10 segments); KM: opponent under-searched. |  |
| A6 - GMM | 0.0266 [0.0175, 0.0358] | 0.0413 [0.0342, 0.0482] | A6: 444 configs over 3 free axes (N, m0, tau); GMM: 91 configs over 2 free axes (k, a) Flags: A6: edge-limited (N); GMM: span-limited (no k reaches <= 10 segments); GMM: opponent under-searched. |  |
| KM@base - KM-LF | 0.0062 [0.0037, 0.0089] | -0.0007 [-0.0019, 0.0005] | KM@base: 11 configs over 1 free axes (k); KM-LF: 11 configs over 1 free axes (k) Flags: KM-LF: edge-limited (k). | like-for-like: both sides searched the same configurations, one with labels and one without |
| KM - KM-LF | 0.2109 [0.1968, 0.2246] | 0.1267 [0.1140, 0.1391] | KM: 91 configs over 2 free axes (k, a); KM-LF: 11 configs over 1 free axes (k) Flags: KM: span-limited (no k reaches <= 10 segments); KM-LF: edge-limited (k). | includes the label-triggered extension and the label-selected a |
| GMM@base - GMM-LF | 0.0118 [0.0097, 0.0141] | 0.0045 [0.0036, 0.0055] | GMM@base: 11 configs over 1 free axes (k); GMM-LF: 11 configs over 1 free axes (k) Flags: GMM-LF: edge-limited (k). | like-for-like: both sides searched the same configurations, one with labels and one without |
| GMM - GMM-LF | 0.2385 [0.2248, 0.2520] | 0.1511 [0.1374, 0.1644] | GMM: 91 configs over 2 free axes (k, a); GMM-LF: 11 configs over 1 free axes (k) Flags: GMM: span-limited (no k reaches <= 10 segments); GMM-LF: edge-limited (k). | includes the label-triggered extension and the label-selected a |
| A6 - SKW | 0.0011 [-0.0014, 0.0037] | -0.0002 [-0.0020, 0.0016] | A6: 444 configs over 3 free axes (N, m0, tau); SKW: 0 configs over 0 free axes () Flags: A6: edge-limited (N). |  |
| B - C6 | -0.0216 [-0.0304, -0.0124] | 0.0256 [0.0178, 0.0336] | B: 84 configs over 2 free axes (sigma_g, k); C6: 1008 configs over 4 free axes (sigma_c, q_hi, sigma_g, k) Flags: C6: edge-limited (sigma_c); C6: edge-limited (q_hi); C6: baseline under-searched; C6: baseline under-searched. |  |
| A6 - B | 0.0006 [-0.0077, 0.0089] | -0.0071 [-0.0140, -0.0001] | A6: 444 configs over 3 free axes (N, m0, tau); B: 84 configs over 2 free axes (sigma_g, k) Flags: A6: edge-limited (N); B: opponent under-searched. |  |
| C6 - E1 | 0.1738 [0.1599, 0.1867] | 0.0855 [0.0735, 0.0972] | C6: 1008 configs over 4 free axes (sigma_c, q_hi, sigma_g, k); E1: 2268 configs over 5 free axes (month, sigma_c, q_hi, sigma_g, k) Flags: C6: edge-limited (sigma_c); C6: edge-limited (q_hi); C6: baseline under-searched; C6: baseline under-searched; E1: extension cut by cost rule (E1 extension); E1: edge-limited (sigma_c); E1: edge-limited (q_hi); E1: span-limited; E1: control under-searched; E1: control under-searched. |  |


Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle): with six NDVI dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6–43.7%). No gate size bin (core pixels: small 20–49, medium 50–199, large ≥ 200) reaches a lower CI bound of 60% (54.3%, 59.1%, 55.4%), so this table supports no field-level claim in any size bin. Heavy under-segmentation is expected. The gate bins are not this table's XS/S/M/L bins.

Label-free rows (A6-LF, C6-LF-Esp, C6-LF, KM-LF, GMM-LF): label-free selection: parameters chosen by an internal criterion that reads no mask (C6-LF: fixed constants, no selection); the NDVI feature was chosen after the validation-label separability gate, and the grids were fixed by authors who knew label-derived field-size statistics.


## T9 stratified (EXPLORATORY)

| tertile | n parcels | recall A6 | recall A1 | delta [95% CI] | p_holm |
|---|---|---|---|---|---|
| 0 | 8809 | 0.1996 | 0.0509 | 0.1487 [0.1327, 0.1651] | < 0.0001 |
| 1 | 8806 | 0.2139 | 0.0864 | 0.1275 [0.1131, 0.1419] | < 0.0001 |
| 2 | 8808 | 0.3001 | 0.2075 | 0.0925 [0.0804, 0.1051] | < 0.0001 |

2465 parcels without a neighbour contrast (in no tertile, so in no row above).

Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle): with six NDVI dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6–43.7%). No gate size bin (core pixels: small 20–49, medium 50–199, large ≥ 200) reaches a lower CI bound of 60% (54.3%, 59.1%, 55.4%), so this table supports no field-level claim in any size bin. Heavy under-segmentation is expected. The gate bins are not this table's XS/S/M/L bins.

## T8 sensitivity

| Arm | macro F1 masked | macro F1 skipped chips (zero denominator) |
|---|---|---|
| A6 | 0.2510 [0.2323, 0.2693] | 5 |
| A1 | 0.1320 [0.1197, 0.1453] | 5 |
| Amean | 0.1237 [0.1123, 0.1351] | 4 |
| C6 | 0.2668 [0.2471, 0.2859] | 6 |
| C6-LF | 0.1516 [0.1337, 0.1705] | 7 |
| A6-LF | 0.2399 [0.2201, 0.2592] | 7 |
| C6-LF-Esp | 0.2078 [0.1915, 0.2242] | 6 |
| FG | 0.0206 [0.0177, 0.0238] | 6 |
| FS | 0.0002 [0.0001, 0.0003] | 1 |
| KM | 0.2248 [0.2074, 0.2421] | 5 |
| GMM | 0.2327 [0.2150, 0.2505] | 5 |
| KM-LF | 0.0294 [0.0254, 0.0337] | 4 |
| GMM-LF | 0.0186 [0.0169, 0.0203] | 1 |
| SKW | 0.2520 [0.2336, 0.2702] | 4 |
| B | 0.2542 [0.2357, 0.2720] | 6 |
| E1 | 0.1345 [0.1222, 0.1470] | 6 |
| A6@base | 0.2519 [0.2327, 0.2712] | 7 |
| C6@base | 0.2363 [0.2195, 0.2528] | 3 |
| KM@base | 0.0344 [0.0307, 0.0382] | 1 |
| GMM@base | 0.0316 [0.0280, 0.0354] | 2 |

Unweighted OS and US (0 = perfect):

| Arm | OS unweighted | US unweighted |
|---|---|---|
| A6 | 0.2028 [0.1950, 0.2106] | 0.6691 [0.6499, 0.6891] |
| A1 | 0.2428 [0.2353, 0.2505] | 0.7545 [0.7401, 0.7685] |
| Amean | 0.2257 [0.2189, 0.2329] | 0.7772 [0.7641, 0.7902] |
| C6 | 0.1714 [0.1616, 0.1811] | 0.6335 [0.6131, 0.6554] |
| C6-LF | 0.1106 [0.1048, 0.1161] | 0.8481 [0.8344, 0.8607] |
| A6-LF | 0.1760 [0.1696, 0.1825] | 0.7205 [0.7028, 0.7382] |
| C6-LF-Esp | 0.1425 [0.1343, 0.1505] | 0.7587 [0.7418, 0.7751] |
| FG | 0.3282 [0.3143, 0.3420] | 0.7320 [0.7164, 0.7476] |
| FS | 0.8943 [0.8844, 0.9022] | 0.0746 [0.0651, 0.0861] |
| KM | 0.2234 [0.2148, 0.2320] | 0.6311 [0.6146, 0.6498] |
| GMM | 0.2247 [0.2163, 0.2330] | 0.6247 [0.6066, 0.6444] |
| KM-LF | 0.0971 [0.0886, 0.1061] | 0.9401 [0.9361, 0.9438] |
| GMM-LF | 0.4172 [0.4033, 0.4301] | 0.4706 [0.4511, 0.4940] |
| SKW | 0.2035 [0.1958, 0.2110] | 0.6688 [0.6498, 0.6885] |
| B | 0.1656 [0.1557, 0.1749] | 0.6711 [0.6526, 0.6914] |
| E1 | 0.1648 [0.1560, 0.1730] | 0.7924 [0.7795, 0.8053] |
| A6@base | 0.2014 [0.1940, 0.2089] | 0.6725 [0.6533, 0.6923] |
| C6@base | 0.1928 [0.1824, 0.2033] | 0.6297 [0.6087, 0.6519] |
| KM@base | 0.1607 [0.1498, 0.1708] | 0.8682 [0.8600, 0.8766] |
| GMM@base | 0.2266 [0.2143, 0.2382] | 0.7700 [0.7572, 0.7832] |

Multipart-split sensitivity (each 4-connected component of a field ID is its own reference parcel), F1 beside the primary:

| Arm | F1 masked (split) | F1 masked (primary) | F1 unmasked (split) | F1 unmasked (primary) |
|---|---|---|---|---|
| A6 | 0.2062 [0.1931, 0.2194] | 0.2840 | 0.1576 [0.1466, 0.1684] | 0.1988 |
| A1 | 0.1022 [0.0952, 0.1097] | 0.1408 | 0.0765 [0.0705, 0.0825] | 0.0958 |
| Amean | 0.0955 [0.0885, 0.1028] | 0.1337 | 0.0645 [0.0589, 0.0700] | 0.0797 |
| C6 | 0.2294 [0.2143, 0.2441] | 0.3050 | 0.1516 [0.1388, 0.1641] | 0.1802 |
| C6-LF | 0.0851 [0.0771, 0.0938] | 0.1276 | 0.0757 [0.0687, 0.0831] | 0.1074 |
| A6-LF | 0.1869 [0.1743, 0.1997] | 0.2660 | 0.1517 [0.1411, 0.1622] | 0.1996 |
| C6-LF-Esp | 0.1546 [0.1437, 0.1659] | 0.2192 | 0.1200 [0.1113, 0.1286] | 0.1550 |
| FG | 0.0185 [0.0166, 0.0206] | 0.0249 | 0.0142 [0.0126, 0.0158] | 0.0175 |
| FS | 0.0005 [0.0004, 0.0005] | 0.0001 | 0.0002 [0.0002, 0.0002] | 0.0000 |
| KM | 0.1835 [0.1707, 0.1966] | 0.2406 | 0.1198 [0.1083, 0.1311] | 0.1410 |
| GMM | 0.1952 [0.1829, 0.2081] | 0.2574 | 0.1323 [0.1208, 0.1437] | 0.1575 |
| KM-LF | 0.0251 [0.0220, 0.0285] | 0.0297 | 0.0136 [0.0115, 0.0157] | 0.0143 |
| GMM-LF | 0.0239 [0.0213, 0.0265] | 0.0189 | 0.0082 [0.0070, 0.0095] | 0.0064 |
| SKW | 0.2057 [0.1928, 0.2186] | 0.2829 | 0.1579 [0.1470, 0.1685] | 0.1990 |
| B | 0.2069 [0.1935, 0.2204] | 0.2833 | 0.1628 [0.1510, 0.1743] | 0.2059 |
| E1 | 0.0929 [0.0861, 0.1004] | 0.1312 | 0.0732 [0.0676, 0.0790] | 0.0948 |
| A6@base | 0.2040 [0.1912, 0.2168] | 0.2818 | 0.1562 [0.1455, 0.1668] | 0.1977 |
| C6@base | 0.2098 [0.1964, 0.2229] | 0.2748 | 0.1347 [0.1235, 0.1458] | 0.1577 |
| KM@base | 0.0349 [0.0310, 0.0388] | 0.0359 | 0.0144 [0.0124, 0.0166] | 0.0136 |
| GMM@base | 0.0331 [0.0295, 0.0368] | 0.0307 | 0.0123 [0.0104, 0.0143] | 0.0109 |

frame-off delta F1 masked 0.1386 [0.1287, 0.1482]; unmasked 0.0982 [0.0903, 0.1059]

S-empty (12 empty chips): A6 P unmasked 0.1723, F1 unmasked 0.1953; A1 P unmasked 0.0814, F1 unmasked 0.0938; Amean P unmasked 0.0626, F1 unmasked 0.0775; C6 P unmasked 0.1294, F1 unmasked 0.1749; C6-LF P unmasked 0.1654, F1 unmasked 0.1059; A6-LF P unmasked 0.2042, F1 unmasked 0.1966; C6-LF-Esp P unmasked 0.1451, F1 unmasked 0.1508; FG P unmasked 0.0146, F1 unmasked 0.0172; FS P unmasked 0.0000, F1 unmasked 0.0000; KM P unmasked 0.0964, F1 unmasked 0.1353; GMM P unmasked 0.1106, F1 unmasked 0.1512; KM-LF P unmasked 0.0082, F1 unmasked 0.0133; GMM-LF P unmasked 0.0030, F1 unmasked 0.0059; SKW P unmasked 0.1727, F1 unmasked 0.1955; B P unmasked 0.1814, F1 unmasked 0.2015; E1 P unmasked 0.0900, F1 unmasked 0.0925; A6@base P unmasked 0.1723, F1 unmasked 0.1941; C6@base P unmasked 0.1089, F1 unmasked 0.1528; KM@base P unmasked 0.0069, F1 unmasked 0.0126; GMM@base P unmasked 0.0052, F1 unmasked 0.0100

Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle): with six NDVI dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6–43.7%). No gate size bin (core pixels: small 20–49, medium 50–199, large ≥ 200) reaches a lower CI bound of 60% (54.3%, 59.1%, 55.4%), so this table supports no field-level claim in any size bin. Heavy under-segmentation is expected. The gate bins are not this table's XS/S/M/L bins.

## T6 how parameters were set

| Arm | params | mechanism | data read | base grid | extension values applied | configs base | configs effective | free axes | flags |
|---|---|---|---|---|---|---|---|---|---|
| A6 | {"N": 12000, "m0": 0.16, "tau": 0.6812920690579608} | val-F1 | validation masks (scored chips) | N: [1500, 3000, 6000]; m0: [0.05, 0.16, 0.5]; tau: 37 values, 0.001 to 1000 (333 configs) | N high: [12000] (edge) | 333 | 444 | N,m0,tau | edge-limited (N) |
| A1 | {"N": 3000, "m0": 0.16, "month": 4, "tau": 0.46415888336127775} | val-F1 | validation masks (scored chips) | month: [0, 1, 2, 3, 4, 5]; N: [1500, 3000, 6000]; m0: [0.05, 0.16, 0.5]; tau: 37 values, 0.001 to 1000 (1998 configs) | none | 1998 | 1998 | month,N,m0,tau |  |
| Amean | {"N": 3000, "m0": 0.16, "tau": 0.21544346900318823} | val-F1 | validation masks (scored chips) | N: [1500, 3000, 6000]; m0: [0.05, 0.16, 0.5]; tau: 37 values, 0.001 to 1000 (333 configs) | none | 333 | 333 | N,m0,tau |  |
| C6 | {"k": 0.7071067811865476, "q_hi": 0.8, "sigma_c": 0.5, "sigma_g": 1.0} | val-F1 | validation masks (scored chips) | sigma_c: [1, 2]; q_hi: [0.85, 0.9, 0.95]; sigma_g: [1, 2, 3]; k: 21 values, 0.007812 to 8 (378 configs) | sigma_c low: [0.5] (edge); q_hi low: [0.8] (edge); sigma_g low: [0.5] (edge) | 378 | 1008 | sigma_c,q_hi,sigma_g,k | edge-limited (sigma_c); edge-limited (q_hi); baseline under-searched |
| C6-LF | {"k": 1.0, "q_hi": 0.9, "sigma_c": 1.0, "sigma_g": 2.0} | fixed | nothing | none (0 configs) | none | 0 | 0 |  |  |
| A6-LF | {"N": 3000, "m0": 0.16, "tau": 1.0} | espindola | images only | N: [1500, 3000, 6000]; m0: [0.05, 0.16, 0.5]; tau: 37 values, 0.001 to 1000 (333 configs) | none | 333 | 333 | N,m0,tau |  |
| C6-LF-Esp | {"k": 0.7071067811865476, "q_hi": 0.85, "sigma_c": 2.0, "sigma_g": 1.0} | espindola | images only | sigma_c: [1, 2]; q_hi: [0.85, 0.9, 0.95]; sigma_g: [1, 2, 3]; k: 21 values, 0.007812 to 8 (378 configs) | none | 378 | 378 | sigma_c,q_hi,sigma_g,k |  |
| FG | {"rule": "square blocks, side from frozen A6's per-chip segment count"} | derived | nothing beyond frozen A6 | none (0 configs) | none | 0 | 0 |  |  |
| FS | {"N": 12000, "m0": 0.16} | derived | nothing beyond frozen A6 | none (0 configs) | none | 0 | 0 |  |  |
| KM | {"a": 49, "k": 12} | val-F1 | validation masks (scored chips) | k: 11 values, 2 to 12; a: [1, 4, 9, 16, 25, 49] (66 configs) | k high: [13, 14] (edge); a high: [100] (edge) | 66 | 91 | k,a | span-limited (no k reaches <= 10 segments) |
| GMM | {"a": 49, "k": 12} | val-F1 | validation masks (scored chips) | k: 11 values, 2 to 12; a: [1, 4, 9, 16, 25, 49] (66 configs) | k high: [13, 14] (edge); a high: [100] (edge) | 66 | 91 | k,a | span-limited (no k reaches <= 10 segments) |
| KM-LF | {"a": 1, "k": 2} | silhouette | images only | k: 11 values, 2 to 12 (11 configs) | none | 11 | 11 | k | edge-limited (k) |
| GMM-LF | {"a": 1, "k": 12} | bic | images only | k: 11 values, 2 to 12 (11 configs) | none | 11 | 11 | k | edge-limited (k) |
| SKW | {"N": 12000, "m0": 0.16, "n_clusters": "frozen A6's per-chip segment count"} | derived | nothing beyond frozen A6 | none (0 configs) | none | 0 | 0 |  |  |
| B | {"k": 0.7071067811865476, "sigma_g": 1.0} | val-F1 | validation masks (scored chips) | sigma_g: [1, 2, 3]; k: 21 values, 0.007812 to 8 (63 configs) | sigma_g low: [0.5] (edge) | 63 | 84 | sigma_g,k |  |
| E1 | {"k": 0.1767766952966369, "month": 4, "q_hi": 0.85, "sigma_c": 1.0, "sigma_g": 2.0} | val-F1 | validation masks (scored chips) | month: [0, 1, 2, 3, 4, 5]; sigma_c: [1, 2]; q_hi: [0.85, 0.9, 0.95]; sigma_g: [1, 2, 3]; k: 21 values, 0.007812 to 8 (2268 configs) | none applied (extension cut by cost rule) | 2268 | 2268 | month,sigma_c,q_hi,sigma_g,k | extension cut by cost rule (E1 extension); edge-limited (sigma_c); edge-limited (q_hi); span-limited; control under-searched |
| A6@base | {"N": 6000, "m0": 0.16, "tau": 0.6812920690579608} | derived | validation masks (scored chips): the F1 argmax on the base grid | N: [1500, 3000, 6000]; m0: [0.05, 0.16, 0.5]; tau: 37 values, 0.001 to 1000 (333 configs) | none | 333 | 333 | N,m0,tau |  |
| C6@base | {"k": 0.5, "q_hi": 0.85, "sigma_c": 1.0, "sigma_g": 1.0} | derived | validation masks (scored chips): the F1 argmax on the base grid | sigma_c: [1, 2]; q_hi: [0.85, 0.9, 0.95]; sigma_g: [1, 2, 3]; k: 21 values, 0.007812 to 8 (378 configs) | none | 378 | 378 | sigma_c,q_hi,sigma_g,k |  |
| KM@base | {"a": 1, "k": 3} | derived | validation masks (scored chips): the F1 argmax on the base grid, restricted to the X-LF space | k: 11 values, 2 to 12 (11 configs) | none | 11 | 11 | k |  |
| GMM@base | {"a": 1, "k": 4} | derived | validation masks (scored chips): the F1 argmax on the base grid, restricted to the X-LF space | k: 11 values, 2 to 12 (11 configs) | none | 11 | 11 | k |  |

label-free selection: parameters chosen by an internal criterion that reads no mask (C6-LF: fixed constants, no selection); the NDVI feature was chosen after the validation-label separability gate, and the grids were fixed by authors who knew label-derived field-size statistics.

C6-LF: adopted unmodified from Watkins where Watkins states a value; the rest a priori; not validated for this imagery.

Amean: row cut (week) and restored (full) after reading the validation-label separability gate (R12).


## T7 label-touch log

| id | what | labels read (split) | used for | revisited | status |
|---|---|---|---|---|---|
| R01 | FR_52612 test mask parsed (63 fields, extent 0.296) | test | nothing; chip excluded (Fatimah 2026-12-01) | n/a | performed |
| R02 | FR_10130 test mask bytes pulled, not parsed | test | nothing; excluded | n/a | performed |
| R03 | FR_39382 test imagery opened | test (image) (test) | nothing; excluded | n/a | performed |
| R04 | every test mask classified empty or non-empty by file size (44 empty) | test | nothing chosen; known when the empty-chip rule was fixed; disclosed | n/a | performed |
| R05 | test.csv read in full, including the label-derived pixel counts | test | nothing chosen; known to the authors of the LD Appendix B constants; disclosed | n/a | performed |
| R06 | SI_1696 test mask parsed (research sweep) | test | nothing; SI_1696 excluded | n/a | performed |
| R07 | size-only reads of the FR_30411, SE_18562 and ES_2180 test images | test (file size) (test) | nothing; disclosed | n/a | performed |
| R08 | Phase 0 review: one ls -la of /tmp/ai4b_verify/data2, its output cut before SI_1696; one find -name printed the name; nothing opened | test (file name) (test) | nothing | n/a | performed |
| R09 | grid, bin and span constants (LD Appendix B; WS 6.3) | train, val and test size statistics known to the authors (train+val+test) | N grid, size bins, span bounds, empty rule | no | performed |
| R10 | pilot segment counts and NDVI s.d. on FR_11390 and FR_12063 | none (imagery only) (none) | τ, m0 and k ranges | no | performed |
| R11 | Phase 0 mask preflight: guards M1–M7, 15 empty, FR_16124 waiver | FR val masks (val) | scored set; halt or continue | no | performed |
| R12 | Phase 0 separability gate, NDVI (v1 and v2 runs) | FR val masks (val) | building Track A; choosing NDVI over 24 bands (ADR 0009); the gate caveat C1 wording; cutting (week) and restoring (full) the Amean row, and with it the Holm contrasts A6 − Amean and Amean − A1 | no | performed |
| R13 | week build: the driver probe of the FR_11390 mask; two 9-chip dry runs (/tmp/drv_dry, /tmp/drv_dry2) | FR val masks (val) | nothing; quarantined | no | performed |
| R14 | week sweep runs 1–3: counts on 255 scored chips (pre-fix code) | FR val masks (val) | nothing; superseded and never read | no | performed |
| R15 | 255-chip rehearsal in /tmp/drv_full (selection, freeze, tables, figures); the reviewer's read of its parameters and flags; the 43- and 255-chip floors checks; the agreement numbers on 43 chips, which the project lead read and reported to Fatimah | FR val masks (val) | no parameter chosen; quarantined | yes: the chip rule (R18) and the decision to allow one grid extension (R23) were made after a reviewer had read the rehearsal's selected parameters and edge flags; the extension values are LD 5.3.c's, fixed before any score. Authorship disclosure: Section 0 | performed |
| R16 | fix engineer: a three-mask smoke run (FR_11390, FR_12063, FR_12606) with placeholder parameters, output deleted | FR val masks (val) | nothing | no | performed |
| R17 | integrity review: an audit-hook trace confirming the LF selection opened no mask | none | confirmation only | no | performed |
| R18 | chip rule: the 12 chips excluded (Section 3.2) | none (image only) (none) | every chip set, every split | decided after R15's scores existed; its stated reasons do not depend on them | performed |
| R19 | week French stress-chip rule (kept as val-stress.png) | FR val masks (val) | figure only | no | performed |
| R20 | env_check.py, the real-file check in the venv | FR val masks (val) | environment gate only (must equal R11) | no | performed |
| R21 | full sweep: the validation objective's counts on the 255 scored chips | FR val masks (val) | every val-tuned parameter (A6, A1, Amean, C6, E1, B, KM, GMM) | no | performed |
| R22 | label-free selections A6-LF, C6-LF-Esp, KM-LF, GMM-LF, from sweep/LF/ only; C6-LF fixed | none | those rows' parameters | no | performed |
| R23 | the one logged grid extension (the edge trigger reads val F1; the span trigger reads counts over the label-derived scored set) | FR val masks (val) | which axes extend, once | once, by rule; the decision to allow it came after R15 (see R15) | performed |
| R24 | SI stress-set screening (≥ 20 non-frame parcels; figure chip) | SI train masks (train) | which chips form the OOD set | no | performed |
| R25 | validation evaluation after the freeze: tables, Holm, stratified analysis, sensitivity rows, block bootstrap, figures including the hero pair from the R12 pair table and the F10 crops | FR val masks; gate pair table (val) | reporting only | never | performed |
| R26 | rehearsal of the test scripts on validation | FR val masks (val) | reproducing the tables exactly; nothing chosen | never | performed |
| R27 | SI stress-row scoring | SI train masks (train) | reporting only (OOD row) | never | performed |
| R28 | demo export: reference layers, per-object statuses, chip numbers | FR val masks (val) | display only | never | performed |
| R29 | test read 1 (after the GO) | FR test masks (test) | reporting only | never | performed |
| R30 | demo export of test chips from read-1 artefacts (read_1/tuples, object_tables, ref_rasters); no mask opened | FR test reference data, as already read by R29 (test) | display only | never | planned |
| R31 | DRIVER dry run: 10 France validation chips (FR_16124, the lowest-id empty-mask LF chip, and the first 8 other LF chips by sorted id) end to end into the scratch root results/dryrun/: sweep on the original grids, selection, extension step, freeze, validation tables, figures, then predict and score through the test-read scripts in rehearsal mode (never configs/frozen.json) | FR val masks (the 8 scored dry-run chips; the empty chip and FR_16124 are opened by the rehearsal's guards) (val) | nothing chosen: wiring, timing and the cost projection only; scratch outputs, quarantined from every real root | no | performed |
| R32 | full-build correctness review: 30 France validation masks (scored[::8][:30]) opened to check the agreement of metrics.py with an independent scorer at index-rule mid-grid configurations; a first run crashed in segment_track_a before any io.load_mask call and opened no mask, the rerun opened the 30 masks | FR val masks (30 scored chips) (val) | nothing chosen: agreement of two scorers only; no score read or reported | no | performed |
| R33 | exposure of the R31 dry run's outcomes: the dry-run selected parameters, masked F1 and edge flags (8 scored France validation chips) were relayed by DRIVER to the project lead and read by the full-build integrity review (tables.md T1, T6, Holm rows; selection re-run). They were also read by the engineer run that applied the review findings (dry-run frozen.json parameters, chosen masked F1 and flags; tables.json T8 macro F1, unweighted OS/US, unmasked-objective, Spearman and k-curve values; one tables.md render, since deleted), used for nothing. This row does not edit R31. The G2 tier decision, the lead fixture review and ADR 0013 come after this exposure | outcomes computed from FR val masks (8 scored dry-run chips); no further mask opened (val) | nothing chosen: disclosure of exposure only; scratch outputs, quarantined from every real root | yes: read after the dry-run scores existed; no choice depends on it | performed |
| R34 | engineer re-run of the R31 10-chip dry run after the review fixes (same 10 France validation chips) into the fresh scratch root results/dryrun/rerun-fixes/: sweep, selection, extension step, freeze, validation tables, figures, then predict and score through the test-read scripts in rehearsal mode (never configs/frozen.json), to confirm the rehearsal still reproduces its tables exactly | FR val masks (the 8 scored dry-run chips; the empty chip and FR_16124 are opened by the rehearsal's guards) (val) | nothing chosen: wiring and exact-reproduction check only; scratch outputs quarantined from every real root; no output read for any choice | no | performed |
| R35 | sweep audit (lead review): 3 FR validation masks re-scored for a determinism check of the sweep, ids by fixed rule (sorted scored ids at positions len//4, len//2, 3*len//4: FR_26564, FR_40956, FR_51956); the sweep's own per-chip worker re-run into a scratch directory under results/review-full/sweep-audit/ and its npz compared bitwise with the sweep's | FR val masks (3 scored chips) (val) | nothing chosen | no | performed |

Authorship and exposure: this revision's author opened no R13-R15 output (no file under /tmp/drv_full, /tmp/drv_dry, /tmp/drv_dry2, no floors_check.log, no score file of the week sweep). Whether the author of the first draft of the build spec read any R13-R15 output is not recorded; the project lead's answer follows.

Worklog answer about the draft author: no R13-R15 output was opened. The project lead checked all 46 entries in the first draft's working log. It opened nothing under /tmp/drv_full, /tmp/drv_dry or /tmp/drv_dry2 and did not open floors_check.log. From the halted week sweep it read results/val/cost.json and results/val/sweep_timing.json (timings), the first file names in results/val/sweep, and the first 20 and last 15 lines of results/val/sweep_run*.log; that output holds no score, selected parameter or flag. It listed the directory names in results/review-week and opened no file there.

SKW agreement with A6 over 269 chips: VI mean 0.6429, median 0.5752; ARI mean 0.8258, median 0.8460.

## Exposure

- Test chips scored: 269.
- Test chips within 2560 m of a validation chip (gap <= 2560 m, i.e. the chips touch or overlap or lie within one chip width): 26.
- Test chips whose footprint overlaps a validation chip (gap <= 0 m): 0.

## Test exclusions

- Empty chips (no declared reference parcels), counted: 12: FR_14448, FR_15860, FR_16660, FR_34160, FR_36344, FR_36648, FR_37199, FR_43147, FR_47810, FR_49738, FR_51116, FR_60088.
- Guard-failed chips (excluded identically for every arm): FR_39672: MaskIntegrityError: [M6] FR_39672: distance band has at most 2 distinct values (looks binary).
- Chip-rule and load exclusions at prediction time: FR_14710: chip rule: 13 pixel(s) with no valid month; FR_19648: chip rule: 8 pixel(s) with no valid month; FR_27116: chip rule: 28 pixel(s) with no valid month; FR_54750: chip rule: 8 pixel(s) with no valid month; FR_56961: chip rule: 65 pixel(s) with no valid month; FR_57237: chip rule: 67 pixel(s) with no valid month; FR_57502: chip rule: 235 pixel(s) with no valid month; FR_57783: chip rule: 25 pixel(s) with no valid month; FR_57796: chip rule: 986 pixel(s) with no valid month; FR_58039: chip rule: 920 pixel(s) with no valid month; FR_58641: chip rule: 14 pixel(s) with no valid month; FR_58895: chip rule: 105 pixel(s) with no valid month; FR_59180: chip rule: 425 pixel(s) with no valid month; FR_59448: chip rule: 1777 pixel(s) with no valid month.

## Validation to test drop

| Arm | val F1 masked (selection number) | test F1 masked |
|---|---|---|
| A6 | 0.2722 | 0.2840 |
| A1 | 0.1387 | 0.1408 |
| Amean | 0.1327 | 0.1337 |
| C6 | 0.2870 | 0.3050 |
| C6-LF | 0.1334 | 0.1276 |
| A6-LF | 0.2588 | 0.2660 |
| C6-LF-Esp | 0.2126 | 0.2192 |
| FG | 0.0242 | 0.0249 |
| FS | 0.0001 | 0.0001 |
| KM | 0.2217 | 0.2406 |
| GMM | 0.2448 | 0.2574 |
| KM-LF | 0.0281 | 0.0297 |
| GMM-LF | 0.0167 | 0.0189 |
| SKW | 0.2695 | 0.2829 |
| B | 0.2664 | 0.2833 |
| E1 | 0.1357 | 0.1312 |
| A6@base | 0.2697 | 0.2818 |
| C6@base | 0.2521 | 0.2748 |
| KM@base | 0.0331 | 0.0359 |
| GMM@base | 0.0273 | 0.0307 |

## F6 panel chips

Chips drawn for the F6 panels (seeded draw): FR_17049, FR_35091, FR_46997, FR_24698.

## Limits (fixed list)

Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle): with six NDVI dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6–43.7%). No gate size bin (core pixels: small 20–49, medium 50–199, large ≥ 200) reaches a lower CI bound of 60% (54.3%, 59.1%, 55.4%), so this table supports no field-level claim in any size bin. Heavy under-segmentation is expected. The gate bins are not this table's XS/S/M/L bins.

- Masked scoring is optimistic (unmasked beside it).
- Labels are farmer declarations; 8.8% (8-conn) / 15.4% (4-conn) of IDs are multipart.
- A1 is one NDVI scalar per pixel, so A6 vs A1 tests dates of NDVI, not one multispectral image against six.
- Validation CIs ignore selection.
- FR_16124 is excluded by name.
- France only, 2019, one season.
- C6 is a CEWS-inspired re-implementation, never 'CEWS'.
- Large French parcels validate the pipeline; they do not settle the fragmented case.
