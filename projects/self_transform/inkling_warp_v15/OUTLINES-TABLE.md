# Upper bounds on improvement after choosing the field name

| Method | Correct | Absent name | Wrong action | Wrong name at first miss | Changeable | Upper bound |
|---|---:|---:|---:|---:|---:|---:|
| catalog | 36 | 3 | 31 | 44 | 14 | 50 |
| atlas | 60 | 3 | 11 | 39 | 15 | 75 |
| near | 68 | 3 | 10 | 35 | 12 | 80 |
| shared | 63 | 3 | 11 | 36 | 15 | 78 |

## Word ranges before naming their roles

Over 256 fitting requests, counting how often the complete ordered set of ranges occurs in the top choices.

| Depth | First | First two | First four | First eight | First sixteen |
|---|---:|---:|---:|---:|---:|
| early | 149 | 183 | 217 | 236 | 243 |
| late | 140 | 179 | 210 | 223 | 242 |
| both | 147 | 183 | 215 | 236 | 245 |

## Eight early proposals with the correct action supplied

First uses the best range and its best label. Remaining columns allow an answer-aware choice of range and up to that many names per field.

| Label depth | Rule | First | One | Two | Four | Eight |
|---|---|---:|---:|---:|---:|---:|
| early | ridge | 127 | 182 | 204 | 219 | 224 |
| early | neighbors | 116 | 171 | 203 | 215 | 222 |
| early | mix | 119 | 173 | 203 | 218 | 224 |
| late | ridge | 122 | 177 | 205 | 220 | 224 |
| late | neighbors | 117 | 169 | 191 | 212 | 221 |
| late | mix | 123 | 177 | 199 | 216 | 223 |
| both | ridge | 124 | 182 | 206 | 220 | 224 |
| both | neighbors | 118 | 173 | 198 | 217 | 223 |
| both | mix | 124 | 180 | 205 | 219 | 225 |
