### APIs
SMA Strategy:
```bash
curl --location 'http://localhost:8080/tradebot/v1/strategies/sma?trade_date=2024-03-20&start_date=2024-01-01&end_date=2024-03-20&periods=50%2C100%2C200&smas_line_diff_threshold=2&stock_name=ABB&profit_target=0.05&loss_threshold=0.04' \
--header 'Content-Type: application/json'
--data ''
```

GAINX Strategy:
```bash
curl --location 'http://localhost:8080/tradebot/v1/strategies/gainx?start_date=2024-01-01&end_date=2024-03-20&gainx=20.0&stock_name=ABB.NS&profit_target=0.05&loss_threshold=0.04&bounce=2' \
--header 'Content-Type: application/json'
--data ''
```

BBWithVolumeOscillator Strategy:
```bash
curl --location 'http://localhost:8080/tradebot/v1/strategies/bbwithvolosc?stock_name=PFC.NS&initial_amount=10000.0&start_date=2024-01-01&end_date=2025-02-21&profit_target=0.05&loss_threshold=0.04&window=22&std_dev=2.0&short_period=5&long_period=10&volm_thresholds=2%2C5%2C9'
--header 'Content-Type: application/json'
--data ''
```

SMA Status:
```bash
curl --location 'http://localhost:8080/tradebot/v1/status/bbwithvolosc?initial_amount=10000.0&start_date=2024-01-01&end_date=2025-02-21&window=22&std_dev=2.0&short_period=5&long_period=10&volm_thresholds=2%2C5%2C9&stock_name=CASTROLIND.NS&profit_target=0.05&loss_threshold=0.04' \
--header 'Content-Type: application/json'
--data ''
```

GAINX Status:
```bash
curl --location 'http://localhost:8080/tradebot/v1/status/gainx?bounce=2&start_date=2024-01-01&end_date=2025-02-15&gainx=14&stock_name=CGCL.NS&trade_date=2024-11-21' \
--data ''
```

BBWithVolumeOscillator Status:
```bash
curl --location 'http://localhost:8080/tradebot/v1/status/bbwithvolosc?trade_date=2024-02-06&start_date=2024-01-01&end_date=2025-02-15&window=22&std_dev=2&short_period=5&long_period=10&volm_thresholds=2%2C5%2C9&stock_name=TIMETECHNO.NS' \
--data ''
```


SMA BulkStatus:
```bash
curl --location 'http://localhost:8080/tradebot/v1/bulkstatus/sma?trade_date=2025-02-27&start_date=2024-01-01&periods=50%2C100%2C200&smas_line_diff_threshold=0' \
--header 'Content-Type: application/json'
--data ''
```

GAINX BulkStatus:
```bash
curl --location 'http://localhost:8080/tradebot/v1/bulkstatus/gainx?trade_date=2025-03-25&start_date=2024-01-01&gainx=15&end_date=2025-03-26' \
--header 'Content-Type: application/json' \
--data ''
```

BBWithVolumeOscillator BulkStatus:
```bash
curl --location 'http://localhost:8080/tradebot/v1/bulkstatus/bbwithvolosc?trade_date=2025-03-25&start_date=2024-01-01&end_date=2025-03-26&window=22&std_dev=2.0&short_period=5&long_period=10&volm_thresholds=2%2C5%2C9' \
--header 'Content-Type: application/json'
--data ''
```

Stock Details:
```bash
curl --location 'http://localhost:8080/tradebot/v1/stockdetails?stock_name=ITC.NS&start_date=2025-03-20&end_date=2025-03-22'
--data ''
```