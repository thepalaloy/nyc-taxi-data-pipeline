# Yellow Taxi Data Dictionary and Quality Rules

Source: NYC Taxi and Limousine Commission Yellow Taxi Trip Records.

## Core fields

| Column | Meaning | Expected values | Initial quality treatment |
|---|---|---|---|
| VendorID | Technology provider that submitted the record | 1, 2, 6, 7 | Warning if outside this set |
| tpep_pickup_datetime | Time the meter was engaged | Valid timestamp | Critical if missing |
| tpep_dropoff_datetime | Time the meter was disengaged | Must not be before pickup | Critical if missing or before pickup |
| passenger_count | Driver-reported passenger count | Non-negative integer | Warning if 0 or unusually high |
| trip_distance | Taximeter-reported distance in miles | Non-negative | Warning if 0 or extreme |
| RatecodeID | Final rate code | 1–6, 99, or null | Accept 99/null as unknown |
| PULocationID | Pickup taxi zone | Normally 1–263 | Validate with zone lookup |
| DOLocationID | Drop-off taxi zone | Normally 1–263 | Validate with zone lookup |
| payment_type | Payment method | 0–6 | Validate against dictionary |
| fare_amount | Meter-calculated fare | Numeric | Negative values require review |
| total_amount | Total charged to passenger | Numeric | Negative values require review |
| cbd_congestion_fee | Congestion Relief Zone charge | Numeric | Available from 2025 onward |

## Payment types

| Code | Meaning |
|---:|---|
| 0 | Flex Fare trip |
| 1 | Credit card |
| 2 | Cash |
| 3 | No charge |
| 4 | Dispute |
| 5 | Unknown |
| 6 | Voided trip |

## Rate codes

| Code | Meaning |
|---:|---|
| 1 | Standard rate |
| 2 | JFK |
| 3 | Newark |
| 4 | Nassau or Westchester |
| 5 | Negotiated fare |
| 6 | Group ride |
| 99 | Null or unknown |

## Quality levels

### Critical

Records that cannot safely enter the main warehouse:

- Missing pickup timestamp
- Missing drop-off timestamp
- Drop-off before pickup

### Warning

Records retained with quality flags:

- Pickup outside the file's nominal month
- Pickup and drop-off timestamps are equal
- Trip duration exceeds 24 hours
- Zero or extreme trip distance
- Negative fare or total amount
- Zero or unusually high passenger count
- Unknown or unexpected category values

### Pending lookup validation

- Pickup location ID
- Drop-off location ID