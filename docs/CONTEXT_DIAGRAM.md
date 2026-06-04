# Diagrama de Contexto e Container — Georref Webservice

> Baseado no modelo C4 (Context + Container + Component), renderizado com flowcharts Mermaid estilizados para máxima compatibilidade.

---

## Nível 1 — Contexto do Sistema (C4 Context)

```mermaid
flowchart TB
    user(["👤 Analista / Desenvolvedor<br/><small>Submete imagens e recupera<br/>artefatos georreferenciados</small>"])
    admin(["👤 Administrador<br/><small>Monitora saúde, expira<br/>artefatos, faz backups</small>"])

    georref["🗺️ <b>Georref Webservice</b><br/><small>Georreferencia imagens históricas<br/>automaticamente via CV + IA.<br/>API REST + interface web.</small>"]

    tiles["🌍 Tile Server<br/>XYZ / WMS / WMTS<br/><small>Imagens de referência<br/>do território</small>"]
    hf["🤗 HuggingFace Hub<br/><small>Pesos do modelo<br/>MatchAnything (opcional)</small>"]

    user -->|"HTTPS / REST"| georref
    admin -->|"Dashboard, manutenção"| georref
    georref -->|"Baixa tiles da AOI"| tiles
    georref -->|"Baixa pesos IA (on-demand)"| hf

    classDef person fill:#dbeafe,stroke:#3b82f6,stroke-width:2px,color:#1e3a8a;
    classDef system fill:#e0e7ff,stroke:#6366f1,stroke-width:3px,color:#312e81;
    classDef external fill:#f1f5f9,stroke:#94a3b8,stroke-width:2px,color:#334155,stroke-dasharray:5 4;

    class user,admin person;
    class georref system;
    class tiles,hf external;
```

---

## Nível 2 — Containers (Implantação Docker Compose)

```mermaid
flowchart TB
    user(["👤 Cliente API"])

    subgraph boundary["🗺️ Georref Webservice (Docker Compose)"]
        direction TB
        api["⚡ <b>API Service</b><br/>FastAPI + Uvicorn<br/><small>port 8000</small>"]
        worker["⚙️ <b>Worker Service</b><br/>Celery<br/><small>processa jobs</small>"]
        redis[("🔴 <b>Redis</b><br/>broker + backend")]
        pg[("🐘 <b>PostgreSQL</b><br/>+ PostGIS<br/><small>JobRecords</small>")]
        fsart[("📦 <b>FS: Artefatos</b><br/>COG, GeoJSON, GPKG")]
        fsmodel[("🧠 <b>FS: Modelos IA</b><br/>LightGlue, LoFTR")]
    end

    tiles["🌍 Tile Servers<br/>XYZ / WMS / WMTS"]

    user -->|"REST :8000"| api
    api -->|"enfileira"| redis
    api -->|"persiste/consulta"| pg
    api -->|"serve arquivos"| fsart
    worker -->|"consome"| redis
    worker -->|"lê/salva"| pg
    worker -->|"escreve"| fsart
    worker -->|"carrega pesos"| fsmodel
    worker -->|"baixa tiles"| tiles

    classDef person fill:#dbeafe,stroke:#3b82f6,stroke-width:2px,color:#1e3a8a;
    classDef svc fill:#e0e7ff,stroke:#6366f1,stroke-width:2px,color:#312e81;
    classDef store fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#78350f;
    classDef external fill:#f1f5f9,stroke:#94a3b8,stroke-width:2px,color:#334155,stroke-dasharray:5 4;

    class user person;
    class api,worker svc;
    class redis,pg,fsart,fsmodel store;
    class tiles external;
```

---

## Nível 3 — Componentes do Container API (C4 Component)

```mermaid
flowchart TB
    subgraph api["⚡ API Service"]
        direction TB
        routers["🔌 <b>FastAPI Routers</b><br/><small>10 arquivos em app/api/</small>"]
        applayer["🎯 <b>Application Layer</b><br/><small>JobService,<br/>LocationSearchRegistry</small>"]
        domain["📐 <b>Domain Layer</b><br/><small>frozen dataclasses</small>"]
        infra["💾 <b>Infrastructure</b><br/><small>Json/PostgreSQL repo,<br/>ArtifactStorage</small>"]
        core["🔧 <b>Core Algorithms</b><br/><small>CV, AI, tiling, COG</small>"]
        config["⚙️ <b>Settings</b><br/><small>config.py</small>"]
    end

    routers -->|"delega"| applayer
    routers -->|"acessa artefatos"| infra
    applayer -->|"cria/lê entidades"| domain
    applayer -->|"persiste"| infra
    applayer -->|"usa algoritmos"| core
    infra -->|"serializa"| domain
    core -->|"produz value objects"| domain
    routers -->|"Depends()"| config
    applayer --> config

    classDef l_api fill:#fee2e2,stroke:#ef4444,stroke-width:2px,color:#7f1d1d;
    classDef l_app fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#78350f;
    classDef l_domain fill:#fce7f3,stroke:#ec4899,stroke-width:2px,color:#831843;
    classDef l_infra fill:#dbeafe,stroke:#3b82f6,stroke-width:2px,color:#1e3a8a;
    classDef l_core fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#14532d;
    classDef l_cfg fill:#ede9fe,stroke:#8b5cf6,stroke-width:2px,color:#4c1d95;

    class routers l_api;
    class applayer l_app;
    class domain l_domain;
    class infra l_infra;
    class core l_core;
    class config l_cfg;
```

---

## Topologia de Rede (Docker Compose)

```mermaid
flowchart LR
    host{{"🖥️ Host"}}

    subgraph net["🔗 Docker network: georref_default"]
        direction TB
        api["api:8000"]
        worker["worker"]
        redis[("redis:6379")]
        postgres[("postgres:5432")]
    end

    voldata[("💽 georref-data<br/>/data")]
    volpg[("💽 georref-postgres")]

    host -->|":8000 → API + UI"| api
    host -.->|":6379 (dev)"| redis
    host -.->|":5432 (dev)"| postgres

    api --> redis
    api --> postgres
    worker --> redis
    worker --> postgres
    api --> voldata
    worker --> voldata
    postgres --> volpg

    classDef svc fill:#e0e7ff,stroke:#6366f1,stroke-width:2px,color:#312e81;
    classDef store fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#78350f;
    classDef hostnode fill:#f1f5f9,stroke:#64748b,stroke-width:2px,color:#1e293b;

    class api,worker svc;
    class redis,postgres,voldata,volpg store;
    class host hostnode;
```

---

## Legenda

| Cor | Tipo de elemento |
|---|---|
| 🟦 Azul | Pessoas / Atores |
| 🟪 Roxo/Índigo | Sistema / Serviços internos |
| 🟨 Amarelo | Armazenamento (DB, FS, volumes) |
| ⬜ Cinza tracejado | Sistemas externos |
