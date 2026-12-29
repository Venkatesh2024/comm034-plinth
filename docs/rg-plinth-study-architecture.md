# Plinth in UK South

Azure for Students · rg-plinth-study · 29 December 2026

The Azure resource inventory contains four top-level resources. One Flex Consumption app hosts the HTTP and timer triggers. Both use the same managed identity. The public workbench reads only the last published edition when an editor opens Collection.

The storage account holds deployment code, timer state, cached profiles and a private analytical snapshot. Storage has public blob access and shared keys disabled. The app uses its attached identity to obtain short-lived credentials.

| Resource | Kind | Function |
|---|---|---|
| plinth-71a73a22e1 | Microsoft.Web/sites | Python 3.14 Functions, HTTPS only |
| plinth-71a73a22e1 | Microsoft.Web/serverfarms | FC1, 512 MiB per instance, zero always-ready |
| reader-plinth-71a73a22e1 | User-assigned identity | Storage roles scoped to this account |
| plinth71a73a22e1 | StorageV2 | Standard LRS, private containers and table |

```mermaid
graph TB
  subgraph Compute
    PLAN["FC1 Flex Consumption<br/>512 MiB"]
    HTTP["Gallery<br/>WSGI and Flask"]
    TIMER["PublishEdition<br/>Every eight hours UTC"]
    APP["Azure Functions<br/>plinth-71a73a22e1"]
    PLAN -->|hosts| APP
    APP --> HTTP
    APP --> TIMER
  end
  subgraph Identity
    ID["reader-plinth-71a73a22e1"]
  end
  subgraph Storage
    ST["plinth71a73a22e1<br/>Standard LRS"]
    T["Readings table"]
    E["editions container"]
    D["deploymentpackage and host state"]
    ST --> T
    ST --> E
    ST --> D
  end
  Editor -->|HTTPS| HTTP
  APP -.->|uses| ID
  ID -.->|Blob Data Owner, Queue and Table Data Contributor| ST
  HTTP -->|calculate or reuse| T
  HTTP -->|manual| JOB[Publish]
  TIMER -->|scheduled| JOB
  JOB -->|pending and acknowledge| T
  JOB ==>|conditional write| E
  E -->|snapshot SQL| HTTP
```

The maximum instance count is 40, subject to regional capacity. A process-local cooldown limits accidental repeats of the manual action. It cannot protect a multi-instance service from sustained abuse. Use fictional inputs only and add authentication, retention rules and global request controls before accepting real editorial work.
