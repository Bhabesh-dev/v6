enterprise-data-lake/
│
├── benchmarks/
│ ├── api_benchmark.py
│ └── roi_benchmark.py
│
├── src/
│ ├── api/
│ │ ├── routes/
│ │ │ ├── commands.py
│ │ │ ├── ingestion.py
│ │ │ ├── queries.py
│ │ │ └── registry.py
│ │ └── envelope.py
│ │
│ ├── core/
│ │ ├── db.py
│ │ ├── di_container.py
│ │ └── models.py
│ │
│ └── services/
│ ├── command_service.py
│ ├── ingestion_service.py
│ ├── query_service.py
│ └── registry_service.py
│
├── static/
│ └── swagger.yaml
│
├── .env
├── app.py
├── requirements.txt
├── seed_lake.py
└── streamlit_app.py
