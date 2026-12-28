# Held-out classification accuracy against each hold-out's own GTDB species

Pooled over reads. `other species` = a species of the right genus other than the true one;
`genus` = the right genus without a species call; precision = correct / reads called at species rank.

## 29 clusters whose representative is another strain: species named in GTDB (n = 24)

| arm | species | other species | genus | higher | wrong | unclassified | species precision | reads |
|---|---|---|---|---|---|---|---|---|
| gtdb | 75.11 % | 13.25 % | 3.37 % | 1.04 % | 4.04 % | 3.20 % | 81.55 % | 20,701,656 |
| merged | 78.64 % | 14.06 % | 0.43 % | 0.45 % | 4.10 % | 2.31 % | 81.46 % | 20,701,656 |
| control | 77.66 % | 14.07 % | 0.46 % | 0.53 % | 4.08 % | 3.20 % | 81.29 % | 20,701,656 |

Reads whose call the merge changed, at species rank:

| arm | component | target node | reads | % of all reads | correct species | other species of the genus | wrong |
|---|---|---|---|---|---|---|---|
| merged | refined | minted | 5,285 | 0.03 % | 0.00 % | 71.50 % | 28.50 % |
| merged | refined | in_gtdb | 729,861 | 3.53 % | 78.38 % | 20.55 % | 1.07 % |
| merged | rescued | minted | 6,816 | 0.03 % | 0.00 % | 98.74 % | 1.26 % |
| merged | rescued | in_gtdb | 175,531 | 0.85 % | 90.48 % | 4.70 % | 4.82 % |
| control | refined | in_gtdb | 711,163 | 3.44 % | 74.29 % | 23.96 % | 1.75 % |

## 29 clusters whose representative is another strain: species absent from GTDB (n = 5)

| arm | species | other species | genus | higher | wrong | unclassified | species precision | reads |
|---|---|---|---|---|---|---|---|---|
| gtdb | 0.00 % | 79.97 % | 4.39 % | 2.38 % | 6.02 % | 7.24 % | 0.00 % | 4,561,167 |
| merged | 11.22 % | 80.02 % | 0.18 % | 0.42 % | 6.09 % | 2.07 % | 11.64 % | 4,561,167 |
| control | 0.00 % | 80.73 % | 3.75 % | 2.07 % | 6.21 % | 7.24 % | 0.00 % | 4,561,167 |

Reads whose call the merge changed, at species rank:

| arm | component | target node | reads | % of all reads | correct species | other species of the genus | wrong |
|---|---|---|---|---|---|---|---|
| merged | refined | minted | 280,249 | 6.14 % | 99.35 % | 0.08 % | 0.57 % |
| merged | refined | in_gtdb | 2,527 | 0.06 % | 0.00 % | 30.23 % | 69.77 % |
| merged | rescued | minted | 233,799 | 5.13 % | 99.80 % | 0.01 % | 0.19 % |
| merged | rescued | in_gtdb | 2,122 | 0.05 % | 0.00 % | 61.40 % | 38.60 % |
| control | refined | in_gtdb | 44,317 | 0.97 % | 0.00 % | 78.83 % | 21.17 % |

## all 49 clusters: species named in GTDB (n = 36)

| arm | species | other species | genus | higher | wrong | unclassified | species precision | reads |
|---|---|---|---|---|---|---|---|---|
| gtdb | 76.59 % | 12.71 % | 3.20 % | 0.97 % | 3.54 % | 3.00 % | 82.77 % | 29,385,663 |
| merged | 80.84 % | 13.29 % | 0.32 % | 0.33 % | 3.58 % | 1.65 % | 82.98 % | 29,385,663 |
| control | 79.15 % | 13.32 % | 0.43 % | 0.52 % | 3.58 % | 3.00 % | 82.66 % | 29,385,663 |

Reads whose call the merge changed, at species rank:

| arm | component | target node | reads | % of all reads | correct species | other species of the genus | wrong |
|---|---|---|---|---|---|---|---|
| merged | refined | minted | 5,503 | 0.02 % | 0.00 % | 68.71 % | 31.29 % |
| merged | refined | in_gtdb | 1,034,446 | 3.52 % | 84.60 % | 14.52 % | 0.89 % |
| merged | rescued | minted | 6,816 | 0.02 % | 0.00 % | 98.74 % | 1.26 % |
| merged | rescued | in_gtdb | 389,992 | 1.33 % | 95.72 % | 2.11 % | 2.17 % |
| control | refined | in_gtdb | 949,374 | 3.23 % | 79.45 % | 18.75 % | 1.80 % |

## all 49 clusters: species absent from GTDB (n = 13)

| arm | species | other species | genus | higher | wrong | unclassified | species precision | reads |
|---|---|---|---|---|---|---|---|---|
| gtdb | 0.00 % | 62.48 % | 5.87 % | 5.87 % | 13.72 % | 12.07 % | 0.00 % | 11,038,227 |
| merged | 22.52 % | 62.50 % | 0.08 % | 0.24 % | 13.76 % | 0.89 % | 23.41 % | 11,038,227 |
| control | 0.00 % | 63.92 % | 4.56 % | 5.48 % | 13.98 % | 12.07 % | 0.00 % | 11,038,227 |

Reads whose call the merge changed, at species rank:

| arm | component | target node | reads | % of all reads | correct species | other species of the genus | wrong |
|---|---|---|---|---|---|---|---|
| merged | refined | minted | 1,257,868 | 11.40 % | 99.80 % | 0.02 % | 0.18 % |
| merged | refined | in_gtdb | 3,228 | 0.03 % | 0.00 % | 26.80 % | 73.20 % |
| merged | rescued | minted | 1,231,186 | 11.15 % | 99.96 % | 0.00 % | 0.04 % |
| merged | rescued | in_gtdb | 2,133 | 0.02 % | 0.00 % | 61.09 % | 38.91 % |
| control | refined | in_gtdb | 189,728 | 1.72 % | 0.00 % | 83.73 % | 16.27 % |

## Hold-outs of the two clusters that merge GTDB species

| cluster | own species | arm | species | other species | genus | wrong | unclassified |
|---|---|---|---|---|---|---|---|
| SC_054 | Bacillus haynesii | gtdb | 77.04 % | 5.20 % | 1.22 % | 12.43 % | 3.54 % |
| SC_054 | Bacillus haynesii | merged | 77.04 % | 6.56 % | 0.32 % | 12.44 % | 3.41 % |
| SC_054 | Bacillus haynesii | control | 77.04 % | 6.38 % | 0.36 % | 12.44 % | 3.54 % |
| SC_059 | Bacillus_A anthracis | gtdb | 53.33 % | 32.70 % | 11.19 % | 1.00 % | 1.18 % |
| SC_059 | Bacillus_A anthracis | merged | 53.33 % | 43.47 % | 0.64 % | 1.08 % | 1.16 % |
| SC_059 | Bacillus_A anthracis | control | 53.33 % | 43.55 % | 0.54 % | 1.00 % | 1.18 % |
