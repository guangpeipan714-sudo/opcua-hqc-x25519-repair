```mermaid
---
config:
  theme: base
  themeVariables:
    fontFamily: 'Arial, Helvetica, sans-serif'
    fontSize: 21px
    primaryTextColor: '#192B3C'
    lineColor: '#364C5D'
    edgeLabelBackground: '#FFFFFF'
    background: '#FFFFFF'
  htmlLabels: true
  flowchart:
    htmlLabels: true
    nodeSpacing: 34
    rankSpacing: 47
    curve: bumpX
    padding: 11
    diagramPadding: 6
    wrappingWidth: 330
  themeCSS: |
    .node rect { rx: 18px; ry: 18px; }
    .nodeLabel sub { font-size: 72%; line-height: 0; }
    .field .nodeLabel sub { font-size: 86%; }
    .field .nodeLabel p { width: 214px; line-height: 1.56 !important; }
    .nodeLabel, .nodeLabel p { white-space: nowrap !important; }
    .nodeLabel, .nodeLabel p, foreignObject div { font-family: Arial, Helvetica, sans-serif !important; font-size: 21px !important; line-height: 1.45 !important; margin: 0; }
    .nodeLabel p { padding: 1px 5px !important; }
    .nodeLabel b { font-weight: 700; }
    .nodeLabel i { font-family: 'Times New Roman', serif; font-size: 1.1em; }
    .digest .nodeLabel p, .key .nodeLabel p { width: 187px; line-height: 1.6 !important; }
    .plain .nodeLabel p { width: 222px; text-align: left !important; }
    .value .nodeLabel p { width: 141px; font-size: 28px !important; font-family: 'Times New Roman', serif !important; }
---
flowchart LR
    accTitle: Transaction binding and replay detection
    accDescr: Changing RequestId changes the digest used by the client. Both requests map to one replay key at the server.
    X["<b>Two signed requests</b><br/>Same envelope <i>E</i><sub>C</sub><br/>Same certificates<br/>RequestIds 9 and 10"]:::field
    Q["<b>Request digest</b><br/>Uses RequestId"]:::digest
    K["<b>Replay key</b><br/>Omits RequestId"]:::key
    D["<i>Q</i><sub>9</sub> ≠ <i>Q</i><sub>10</sub>"]:::value
    R["RK<sub>9</sub> = RK<sub>10</sub>"]:::value
    C["<b>Client</b><br/>Match the response to<br/>the pending request"]:::plain
    S["<b>Server</b><br/>Reserve the key once<br/>and reject duplicates"]:::plain
    X --> Q --> D --> C
    X --> K --> R --> S
    classDef field fill:#F4F6F8,stroke:#5C7283,stroke-width:1.5px,color:#1B3245
    classDef digest fill:#DEEFF7,stroke:#346E8F,stroke-width:1.7px,color:#17486F
    classDef key fill:#FFF0D2,stroke:#AF792D,stroke-width:1.7px,color:#754917
    classDef value fill:none,stroke:none,color:#142F48
    classDef plain fill:none,stroke:none,color:#1B3245
    linkStyle default stroke:#2A4051,stroke-width:2px
```
