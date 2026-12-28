# Batch 01: check report

Written by `python -m lab.examples check`; not edited by hand.

- Written: 100
- Kept: 100
- Removed: 0
- Training set, batches 1 to 1: 100 of 500; not complete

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

- Closest exam pair among the kept: TD-0099 and GC-060, score 0.09
- Closest pair of examples among the kept: TD-0081 and TD-0063, score 0.05

## Length of the learning part

Tokens the model learns from: the case, the end of the prompt and the answer. Memory
use follows this number.

- Shortest 180, middle 201, longest 232
- Longest whole line: 4775 tokens; the ceiling is 5376

| Id | Tokens |
|---|---|
| TD-0042 | 232 |
| TD-0019 | 230 |
| TD-0038 | 229 |
| TD-0029 | 228 |
| TD-0027 | 227 |
| TD-0018 | 222 |
| TD-0083 | 219 |
| TD-0003 | 217 |
| TD-0024 | 217 |
| TD-0068 | 217 |
| TD-0015 | 216 |
| TD-0060 | 216 |
| TD-0070 | 216 |
| TD-0043 | 215 |
| TD-0031 | 214 |
| TD-0022 | 213 |
| TD-0033 | 213 |
| TD-0035 | 213 |
| TD-0036 | 213 |
| TD-0063 | 213 |
| TD-0014 | 212 |
| TD-0012 | 211 |
| TD-0037 | 211 |
| TD-0053 | 211 |
| TD-0001 | 210 |
| TD-0002 | 210 |
| TD-0004 | 210 |
| TD-0011 | 210 |
| TD-0025 | 209 |
| TD-0046 | 208 |
| TD-0047 | 208 |
| TD-0013 | 207 |
| TD-0030 | 207 |
| TD-0041 | 207 |
| TD-0065 | 207 |
| TD-0062 | 206 |
| TD-0069 | 206 |
| TD-0081 | 205 |
| TD-0084 | 205 |
| TD-0032 | 204 |
| TD-0016 | 203 |
| TD-0021 | 203 |
| TD-0026 | 203 |
| TD-0059 | 203 |
| TD-0087 | 203 |
| TD-0005 | 202 |
| TD-0017 | 202 |
| TD-0039 | 202 |
| TD-0040 | 201 |
| TD-0064 | 201 |
| TD-0072 | 201 |
| TD-0073 | 201 |
| TD-0090 | 201 |
| TD-0034 | 200 |
| TD-0045 | 200 |
| TD-0048 | 200 |
| TD-0088 | 200 |
| TD-0098 | 200 |
| TD-0020 | 199 |
| TD-0056 | 199 |
| TD-0082 | 199 |
| TD-0049 | 198 |
| TD-0067 | 198 |
| TD-0080 | 198 |
| TD-0094 | 198 |
| TD-0010 | 197 |
| TD-0086 | 197 |
| TD-0091 | 197 |
| TD-0008 | 196 |
| TD-0028 | 196 |
| TD-0095 | 196 |
| TD-0006 | 195 |
| TD-0076 | 195 |
| TD-0085 | 195 |
| TD-0051 | 194 |
| TD-0052 | 194 |
| TD-0055 | 194 |
| TD-0061 | 194 |
| TD-0058 | 193 |
| TD-0071 | 193 |
| TD-0050 | 192 |
| TD-0077 | 192 |
| TD-0079 | 192 |
| TD-0089 | 192 |
| TD-0092 | 192 |
| TD-0009 | 191 |
| TD-0074 | 191 |
| TD-0075 | 191 |
| TD-0078 | 191 |
| TD-0054 | 190 |
| TD-0057 | 190 |
| TD-0096 | 188 |
| TD-0100 | 188 |
| TD-0099 | 187 |
| TD-0023 | 186 |
| TD-0066 | 186 |
| TD-0007 | 184 |
| TD-0097 | 184 |
| TD-0093 | 182 |
| TD-0044 | 180 |
