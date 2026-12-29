# Batch 02: check report

Written by `python -m lab.examples check`; not edited by hand.

- Written: 100
- Kept: 100
- Removed: 0
- Training set, batches 1 to 2: 200 of 500; not complete

| Reason | Removed |
|---|---|
| malformed | 0 |
| review-without-article | 0 |
| length | 0 |
| date | 0 |
| near-copy | 0 |
| surplus | 0 |

## Near-copies

A score above 0.5 is a near-copy (`data/train/near-copy.toml`).

- Closest exam pair among the kept: TD-0142 and GC-009, score 0.09
- Closest pair of examples among the kept: TD-0199 and TD-0098, score 0.16

## Length of the learning part

Tokens the model learns from: the case, the end of the prompt and the answer. Memory
use follows this number.

- Shortest 168, middle 194.5, longest 220
- Longest whole line: 4763 tokens; the ceiling is 5376

| Id | Tokens |
|---|---|
| TD-0141 | 220 |
| TD-0112 | 218 |
| TD-0128 | 216 |
| TD-0126 | 215 |
| TD-0115 | 213 |
| TD-0139 | 213 |
| TD-0143 | 212 |
| TD-0132 | 209 |
| TD-0142 | 208 |
| TD-0113 | 207 |
| TD-0114 | 207 |
| TD-0130 | 207 |
| TD-0187 | 207 |
| TD-0103 | 206 |
| TD-0123 | 206 |
| TD-0140 | 206 |
| TD-0188 | 206 |
| TD-0109 | 205 |
| TD-0120 | 205 |
| TD-0102 | 204 |
| TD-0104 | 204 |
| TD-0127 | 204 |
| TD-0172 | 204 |
| TD-0121 | 203 |
| TD-0164 | 203 |
| TD-0146 | 202 |
| TD-0166 | 202 |
| TD-0118 | 201 |
| TD-0124 | 201 |
| TD-0110 | 200 |
| TD-0134 | 200 |
| TD-0179 | 200 |
| TD-0182 | 200 |
| TD-0183 | 200 |
| TD-0138 | 199 |
| TD-0190 | 199 |
| TD-0101 | 198 |
| TD-0111 | 198 |
| TD-0133 | 198 |
| TD-0184 | 198 |
| TD-0186 | 198 |
| TD-0157 | 197 |
| TD-0161 | 197 |
| TD-0117 | 196 |
| TD-0119 | 196 |
| TD-0199 | 196 |
| TD-0106 | 195 |
| TD-0116 | 195 |
| TD-0131 | 195 |
| TD-0185 | 195 |
| TD-0149 | 194 |
| TD-0151 | 194 |
| TD-0176 | 194 |
| TD-0181 | 194 |
| TD-0125 | 193 |
| TD-0135 | 193 |
| TD-0153 | 193 |
| TD-0173 | 193 |
| TD-0197 | 193 |
| TD-0107 | 192 |
| TD-0165 | 192 |
| TD-0178 | 192 |
| TD-0192 | 192 |
| TD-0137 | 191 |
| TD-0158 | 191 |
| TD-0159 | 191 |
| TD-0167 | 191 |
| TD-0168 | 191 |
| TD-0175 | 191 |
| TD-0180 | 191 |
| TD-0122 | 190 |
| TD-0170 | 190 |
| TD-0189 | 190 |
| TD-0129 | 189 |
| TD-0136 | 189 |
| TD-0145 | 189 |
| TD-0148 | 189 |
| TD-0154 | 189 |
| TD-0155 | 189 |
| TD-0198 | 189 |
| TD-0108 | 187 |
| TD-0152 | 187 |
| TD-0177 | 187 |
| TD-0193 | 187 |
| TD-0194 | 187 |
| TD-0200 | 187 |
| TD-0147 | 186 |
| TD-0169 | 186 |
| TD-0144 | 185 |
| TD-0156 | 185 |
| TD-0162 | 185 |
| TD-0171 | 185 |
| TD-0163 | 184 |
| TD-0174 | 184 |
| TD-0191 | 183 |
| TD-0105 | 179 |
| TD-0196 | 178 |
| TD-0150 | 176 |
| TD-0160 | 175 |
| TD-0195 | 168 |
