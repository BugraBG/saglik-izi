# Frontend ↔ FastAPI sözleşmesi (Buğra için)

Canlı moda geçiş: `js/api-service.js` içinde `USE_MOCK_DATA = false`. Adres: `http://localhost:8000`.

## CORS (zorunlu)
Frontend başka porttan sunulduğu için FastAPI izin vermeli:

```python
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:8765"],
                   allow_methods=["GET"], allow_headers=["Authorization", "Accept"])
```
Frontend: `cd frontend && python -m http.server 8765` (dosyaya çift tıklayarak açmayın).

## Uç noktalar
`{id}` değerleri: `SNT-0045`, `SNT-0082`, aile üyeleri `SNT-0101`…`SNT-0113`, `SNT-0201`…`SNT-0208`.

| Uç nokta | Yanıt | Okunan alanlar |
|---|---|---|
| `GET /mock/enabiz/fhir/Patient/{id}` | Patient | `name[0].text` veya `given`+`family`, `gender`, `birthDate` |
| `GET /mock/enabiz/fhir/Condition?patient={id}` | Bundle | `code.coding[].system/code` (ICD-10), `code.text`, `clinicalStatus`, `verificationStatus` |
| `GET /mock/enabiz/fhir/MedicationStatement?patient={id}` | Bundle | `medicationCodeableConcept.text`, `dosage[0].text`, `status` |
| `GET /mock/enabiz/fhir/AllergyIntolerance?patient={id}` | Bundle | `code.text` |
| `GET /mock/edevlet/soyagaci?patient={id}` | Bundle (FamilyMemberHistory) | aşağıda |

Kayıt yoksa boş Bundle dönün: `{"resourceType":"Bundle","type":"searchset","entry":[]}`.

## Soy ağacı
Akraba adı ve yakınlık adı **göndermeyin**. Onayı olmayan akrabanın tanılarını **göndermeyin**.

```json
{"resourceType":"FamilyMemberHistory","status":"completed",
 "relationship":{"coding":[{"code":"FAMMEMB"}]},
 "extension":[{"url":"https://saglikizi.demo/akrabalik-derecesi","valueInteger":1}],
 "condition":[{"code":{"coding":[{"system":"http://hl7.org/fhir/sid/icd-10","code":"I10"}]}}]}
```
Onay yoksa `condition` yerine:
`"dataAbsentReason":{"coding":[{"code":"withheld"}]}`

Derece genetik yakınlıktır: anne, baba, kardeş, çocuk = 1; dede, nine, amca, hala, teyze, dayı = 2; kuzen = 3.

## Henüz frontend'de simüle olanlar
Skor ve risk modeli, tahliller (`Observation`), tedavi takibi, taramalar, giriş (OAuth `/authorize`, `/token`),
aile katılım onayı ve hekim erişim onayı. Gerçek yetki kontrolü sunucuda yapılmalıdır.
