# Yellow Taxi Data Dictionary and Quality Rules

Source: NYC Taxi and Limousine Commission Yellow Taxi Trip Records.

## Core fields

| Column | Meaning | Expected values | Initial quality treatment |
|---|---|---|---|
| VendorID | Technology provider that submitted the record | 1, 2, 6, 7 | PostgreSQL rejects non-null codes absent from `dim_vendor` |
| tpep_pickup_datetime | Time the meter was engaged | Valid timestamp within the selected month | Quarantine missing, invalid, or outside-month values |
| tpep_dropoff_datetime | Time the meter was disengaged | Valid timestamp after pickup and within 24 hours | Quarantine missing, invalid, or out-of-range values |
| passenger_count | Driver-reported passenger count | Non-negative integer | Warning if 0 or unusually high |
| trip_distance | Taximeter-reported distance in miles | Non-negative | Warning if 0 or extreme |
| RatecodeID | Final rate code | 1–6, 99, or null | Accept 99/null as unknown |
| PULocationID | Pickup taxi zone | See the TLC taxi zone lookup | Retained for optional warehouse joins |
| DOLocationID | Drop-off taxi zone | See the TLC taxi zone lookup | Retained for optional warehouse joins |
| payment_type | Payment method | 0–6 | PostgreSQL rejects non-null codes absent from `dim_payment_type` |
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

Rows quarantined with one reason:

- Missing or invalid pickup timestamp
- Missing or invalid drop-off timestamp
- Pickup outside the selected month
- Drop-off before pickup
- Pickup and drop-off timestamps are equal
- Trip duration exceeds 24 hours

Validation fails when source rows do not equal the sum of validated and quarantined rows.

### Warning

Records retained with quality flags:

- Zero or extreme trip distance
- Negative fare or total amount
- Zero or unusually high passenger count

### Pending lookup validation

- Pickup location ID
- Drop-off location ID
