```mermaid
---
config:
  theme: base
  themeVariables:
    fontFamily: "Arial, sans-serif"
    fontSize: "17.5px"
    primaryTextColor: "#000000"
    lineColor: "#000000"
    edgeLabelBackground: "#ffffff"
  flowchart:
    htmlLabels: true
    diagramPadding: 0
    wrappingWidth: 660
  themeCSS: |
    .cluster rect { x: 0; y: 0; width: 1000px; height: 1165.667px; fill: white !important; stroke: none !important; }
    .cluster-label, .label rect, .nodeLabel br, .edgeLabel br { display: none !important; }
    .node rect.basic { x: 0; y: 0; width: var(--w); height: var(--h); fill: white !important; stroke: #777 !important; stroke-width: .73px !important; filter: none !important; }
    .label { transform: none !important; }
    foreignObject { width: var(--w) !important; height: var(--h) !important; overflow: visible; }
    foreignObject div { width: 100% !important; max-width: none !important; display: block !important; white-space: nowrap !important; line-height: var(--row) !important; text-align: var(--align, center) !important; background: none !important; }
    foreignObject p, .nodeLabel, span.edgeLabel { color: black !important; font: 17.5px/var(--row) Arial, sans-serif !important; margin: 0; padding: 0; background: none !important; }
    span.row { display: block; box-sizing: border-box; height: var(--row); text-align: var(--align, center) !important; white-space: nowrap; }
    span.row.fitted { display: flex; justify-content: var(--align, center); }
    .row em { font-style: normal; display: inline-block; flex: none; transform-origin: var(--origin, center); }
    .row b, .row.strong { font-weight: 700; }
    .row.strong { font-size: 17.8px; }
    .row.hqc { background: #fea; }
    .row.bind { background: #e3dedb; }
    .node.actorBox rect.basic { stroke: black !important; stroke-width: 1px !important; }
    .actorBox .row { font-size: 18.4px; font-weight: 700; }
    .node.stopBar rect.basic { fill: black !important; stroke: none !important; }
    .row sub { font-size: 72%; line-height: 0; }
    .leftNote { --align: left; --origin: left; }
    .rightNote { --align: right; --origin: right; }
    .leftNote .row, .rightNote .row { padding: 0 6px; }
    .row.field { padding: 0 15px; }
    .row.rule { box-shadow: inset 0 0.73px #777; }
    .dotted rect.basic { stroke-dasharray: 1.05 1.75; }
    .node.stage rect.basic { fill: none !important; stroke: #000 !important; stroke-width: .78px !important; stroke-dasharray: 1.05 1.75; }
    .stage .label { transform: translate(var(--dx), -12px) !important; }
    .stage foreignObject { width: var(--title) !important; height: 24px !important; }
    .stage .row { background: white; }
    .node.legend rect.basic { stroke: none !important; fill: none !important; }
    .edgePaths path { stroke: black !important; stroke-width: 1px !important; fill: none !important; marker-end: none !important; }
    g.edgeLabel { --align: center; }
    .atClient { transform: translate(84.5px, 3.9px) !important; --w: 159px; --h: 61.1px; --row: 61.1px; }
    .atClientEnd { transform: translate(130.5px, 1140.1px) !important; --w: 67px; --h: 20.8px; --row: 20.8px; }
    .row .fit22 { transform: scaleX(0.88434); }
    .atDiscovery { transform: translate(424px, 3.9px) !important; --w: 160px; --h: 61.1px; --row: 61.1px; }
    .atDiscoveryEnd { transform: translate(470.5px, 1140.1px) !important; --w: 67px; --h: 20.8px; --row: 20.8px; }
    .atServer { transform: translate(764.5px, 3.9px) !important; --w: 159px; --h: 61.1px; --row: 61.1px; }
    .atServerEnd { transform: translate(810.5px, 1140.1px) !important; --w: 67px; --h: 20.8px; --row: 20.8px; }
    .edgePaths path:nth-child(1) { d: path("M164 110.5 H504 M504 110.5 L495.7 103.35 V117.65 Z") !important; fill: black !important; stroke-width: .88px !important; }
    g.edgeLabel:nth-child(1) { transform: translate(190px, 80.8px) !important; --w: 305px; --h: 24px; --row: 24px; --align: left; }
    .edgePaths path:nth-child(2) { d: path("M504 163.8 H164 M164 163.8 L172.3 156.65 V170.95 Z") !important; fill: black !important; stroke-width: .88px !important; }
    g.edgeLabel:nth-child(2) { transform: translate(174px, 134.1px) !important; --w: 305px; --h: 24px; --row: 24px; --align: right; }
    .atOpening { transform: translate(2px, 191.1px) !important; --w: 996px; --h: 678.6px; --row: 678.6px; --row: 24px; --dx: 561.5px; --title: 267px; }
    .row .fit41 { transform: scaleX(0.87206); }
    .atClientPrepare { transform: translate(6px, 198.9px) !important; --w: 279px; --h: 130px; --row: 26px; }
    .edgePaths path:nth-child(3) { d: path("M164 371.8 H844 M844 371.8 L835.7 364.65 V378.95 Z") !important; fill: black !important; stroke-width: .88px !important; }
    g.edgeLabel:nth-child(3) { transform: translate(192px, 334.3px) !important; --w: 305px; --h: 24px; --row: 24px; --align: left; }
    .row .fit50 { transform: scaleX(0.88216); }
    .row .fit52 { transform: scaleX(0.93825); }
    .row .fit54 { transform: scaleX(0.83230); }
    .atRequest { transform: translate(192px, 361.4px) !important; --w: 126px; --h: 165.36px; --row: 27.56px; }
    .atCertificate { transform: translate(340px, 390px) !important; --w: 143px; --h: 26px; --row: 26px; }
    .row .fit70 { transform: scaleX(0.92029); }
    .row .fit71 { transform: scaleX(0.91473); }
    .row .fit73 { transform: scaleX(0.93915); }
    .row .fit76 { transform: scaleX(0.95094); }
    .atClientNonce { transform: translate(340px, 438.62px) !important; --w: 156px; --h: 122.2px; --row: 24.44px; }
    .atClientSigns { transform: translate(192px, 567px) !important; --w: 115px; --h: 24px; --row: 24px; --align: left; --origin: left; }
    .row .fit80 { transform: scaleX(0.83921); }
    .atToServer { transform: translate(315px, 567px) !important; --w: 165px; --h: 24px; --row: 24px; --align: left; --origin: left; }
    .atServerReply { transform: translate(700px, 387.4px) !important; --w: 294px; --h: 208.26px; --row: 23.14px; }
    .edgePaths path:nth-child(4) { d: path("M844 637 H164 M164 637 L172.3 629.85 V644.15 Z") !important; fill: black !important; stroke-width: .88px !important; }
    g.edgeLabel:nth-child(4) { transform: translate(511px, 599.5px) !important; --w: 305px; --h: 24px; --row: 24px; --align: right; }
    .row .fit102 { transform: scaleX(0.88216); }
    .row .fit104 { transform: scaleX(0.93825); }
    .row .fit106 { transform: scaleX(0.83230); }
    .atResponse { transform: translate(690px, 626.6px) !important; --w: 126px; --h: 165.36px; --row: 27.56px; }
    .row .fit119 { transform: scaleX(0.86599); }
    .row .fit121 { transform: scaleX(0.93700); }
    .row .fit124 { transform: scaleX(0.94395); }
    .row .fit126 { transform: scaleX(0.99841); }
    .row .fit128 { transform: scaleX(0.94434); }
    .atServerNonce { transform: translate(513px, 657.67px) !important; --w: 155px; --h: 159.25px; --row: 22.75px; }
    .row .fit130 { transform: scaleX(0.89157); }
    .atToClient { transform: translate(592px, 821.8px) !important; --w: 121px; --h: 24px; --row: 24px; --align: left; --origin: left; }
    .atServerSigns { transform: translate(715px, 821.8px) !important; --w: 115px; --h: 24px; --row: 24px; --align: left; --origin: left; }
    .atClientCheck { transform: translate(6px, 657.8px) !important; --w: 277px; --h: 197.73px; --row: 21.97px; }
    .row .fit12 { transform: scaleX(0.87091); }
    .atNewToken { transform: translate(2px, 880.1px) !important; --w: 996px; --h: 248.3px; --row: 248.3px; --row: 24px; --dx: 629px; --title: 132px; }
    .edgePaths path:nth-child(5) { d: path("M164 925.6 H844 M844 925.6 L835.7 918.45 V932.75 Z") !important; fill: black !important; stroke-width: .88px !important; }
    g.edgeLabel:nth-child(5) { transform: translate(189px, 895.9px) !important; --w: 420px; --h: 24px; --row: 24px; --align: left; }
    .atServerAccept { transform: translate(690px, 939.9px) !important; --w: 304px; --h: 51.48px; --row: 25.74px; }
    .edgePaths path:nth-child(6) { d: path("M844 1027 H164 M164 1027 L172.3 1019.85 V1034.15 Z") !important; fill: black !important; stroke-width: .88px !important; }
    g.edgeLabel:nth-child(6) { transform: translate(398px, 997.3px) !important; --w: 420px; --h: 24px; --row: 24px; --align: right; }
    .atClientAccept { transform: translate(6px, 1043.9px) !important; --w: 261px; --h: 51.48px; --row: 25.74px; }
    .edgePaths path:nth-child(7) { d: path("M164 65 V1140.1") !important; }
    .edgePaths path:nth-child(8) { d: path("M504 65 V1140.1") !important; }
    .edgePaths path:nth-child(9) { d: path("M844 65 V1140.1") !important; }
    .edgePaths path:nth-child(10) { d: path("M318 402.74 H340") !important; stroke: #777 !important; stroke-width: .73px !important; }
    .edgePaths path:nth-child(11) { d: path("M318 457.86 H340") !important; stroke: #777 !important; stroke-width: .73px !important; }
    .edgePaths path:nth-child(12) { d: path("M668 723.06 H690") !important; stroke: #777 !important; stroke-width: .73px !important; }
    .edgePaths path:nth-child(13) { d: path("M186.8 362.18 V498.55 M192 591.5 H283") !important; stroke-dasharray: 3 3; stroke-width: 1.25px !important; }
    .edgePaths path:nth-child(14) { d: path("M180.7 417.17 V526.11 M315 591.5 H406") !important; stroke-dasharray: 8.3 3.4 1.8 3.4; stroke-width: 1.25px !important; }
    .edgePaths path:nth-child(15) { d: path("M821.2 627.38 V763.75 M715 846.3 H806") !important; stroke-dasharray: 3 3; stroke-width: 1.25px !important; }
    .edgePaths path:nth-child(16) { d: path("M827.3 682.37 V791.31 M592 846.3 H683") !important; stroke-dasharray: 8.3 3.4 1.8 3.4; stroke-width: 1.25px !important; }
---
flowchart TB
    subgraph Page[" "]
        Client["<span class='row'>OPC UA Client</span>"]:::atClient
        ClientEnd[" "]:::atClientEnd
        Discovery["<span class='row fitted'><em class='fit22'>Discovery endpoint</em></span>"]:::atDiscovery
        DiscoveryEnd[" "]:::atDiscoveryEnd
        Server["<span class='row'>OPC UA Server</span>"]:::atServer
        ServerEnd[" "]:::atServerEnd

        Client -->|"<span class='row strong'>GetEndpoints Request</span>"| Discovery
        Discovery -->|"<span class='row strong'>GetEndpoints Response</span>"| Client
        Opening["<span class='row strong'>OPN (ISSUE or RENEW)</span>"]:::atOpening
        ClientPrepare["<span class='row'>Verify server and select Repair</span>
            <span class='row hqc'>Generate HQC key pair</span>
            <span class='row'>Generate X25519 key pair</span>
            <span class='row fitted'><em class='fit41'>Generate <i>N</i><sub>C</sub> and advance generation g</em></span>
            <span class='row bind'>Store Q and pending RequestId</span>"]:::atClientPrepare
        Client -->|"<span class='row strong'>OpenSecureChannel Request</span>"| Server
        Request["<span class='row fitted'><em class='fit50'>Message header</em></span>
            <span class='row rule fitted'><em class='fit52'>Security header</em></span>
            <span class='row rule fitted'><em class='fit54'>Sequence header</em></span>
            <span class='row rule'>Message body</span>
            <span class='row rule'>Padding</span>
            <span class='row rule'>RSA signature</span>"]:::atRequest
        Certificate["<span class='row'>Client certificate</span>"]:::atCertificate
        ClientNonce["<span class='row fitted'><em class='fit70'>Type, mode, lifetime</em></span>
            <span class='row fitted'><em class='fit71'>clientNonce (HOPN)</em></span>
            <span class='row field rule fitted'><em class='fit73'>Header (g) and <i>N</i><sub>C</sub></em></span>
            <span class='row hqc field'>HQC public key</span>
            <span class='row field fitted'><em class='fit76'>X25519 public key</em></span>"]:::atClientNonce
        ClientSigns["<span class='row'>Client signs</span>"]:::atClientSigns
        ToServer["<span class='row fitted'><em class='fit80'>Encrypt to server</em></span>"]:::atToServer
        ServerReply["<span class='row'>Verify client certificate and RSA</span>
            <span class='row'>Check HOPN, g and nonce</span>
            <span class='row bind'>Recompute request digest Q</span>
            <span class='row'>Reserve RK and sync to disk</span>
            <span class='row hqc'>Encapsulate HQC</span>
            <span class='row'>Generate X25519 key and secret</span>
            <span class='row bind'>Derive MS and allocate token</span>
            <span class='row'>Generate server nonce <i>N</i><sub>S</sub></span>
            <span class='row bind'>Compute TH and server MAC</span>"]:::atServerReply

        Server -->|"<span class='row strong'>OpenSecureChannel Response</span>"| Client
        Response["<span class='row fitted'><em class='fit102'>Message header</em></span>
            <span class='row rule fitted'><em class='fit104'>Security header</em></span>
            <span class='row rule fitted'><em class='fit106'>Sequence header</em></span>
            <span class='row rule'>Message body</span>
            <span class='row rule'>Padding</span>
            <span class='row rule'>RSA signature</span>"]:::atResponse
        ServerNonce["<span class='row'>SecurityToken</span>
            <span class='row fitted'><em class='fit119'>serverNonce (HOPN)</em></span>
            <span class='row field rule fitted'><em class='fit121'>Header (g) and <i>N</i><sub>S</sub></em></span>
            <span class='row hqc field'>HQC ciphertext</span>
            <span class='row field fitted'><em class='fit124'>X25519 public key</em></span>
            <span class='row bind field fitted'><em class='fit126'>Request digest Q</em></span>
            <span class='row bind field fitted'><em class='fit128'>Confirmation MAC</em></span>"]:::atServerNonce
        ToClient["<span class='row fitted'><em class='fit130'>Encrypt to client</em></span>"]:::atToClient
        ServerSigns["<span class='row'>Server signs</span>"]:::atServerSigns
        ClientCheck["<span class='row'>Verify RSA protection</span>
            <span class='row'>Match and consume RequestId</span>
            <span class='row'>Check status and both IDs</span>
            <span class='row bind'>Check HOPN, g and Q</span>
            <span class='row hqc'>Decapsulate HQC</span>
            <span class='row'>Derive X25519 shared secret</span>
            <span class='row bind'>Derive MS, TH and verify MAC</span>
            <span class='row'>Check nonce, install c2s keys</span>
            <span class='row'>Enter OPEN</span>"]:::atClientCheck

        NewToken["<span class='row fitted strong'><em class='fit12'>New-token MSG</em></span>"]:::atNewToken
        Client -->|"<span class='row strong'>First c2s MSG with the new TokenId</span>"| Server
        ServerAccept["<span class='row'>Install both sets of keys</span>
            <span class='row'>Verify MSG, confirm client</span>"]:::atServerAccept
        Server -->|"<span class='row strong'>First s2c MSG with the new TokenId</span>"| Client
        ClientAccept["<span class='row'>Install new s2c keys</span>
            <span class='row'>Verify MSG, confirm server</span>"]:::atClientAccept

        Client --- ClientEnd
        Discovery --- DiscoveryEnd
        Server --- ServerEnd
        Request --- Certificate
        Request --- ClientNonce
        Response --- ServerNonce
        Request --- ClientSigns
        Request --- ToServer
        Response --- ServerSigns
        Response --- ToClient

        class Client,Discovery,Server actorBox
        class ClientEnd,DiscoveryEnd,ServerEnd stopBar
        class Opening,NewToken stage
        class ClientPrepare,Request,Certificate,ClientNonce,ClientCheck,ClientAccept leftNote
        class ClientPrepare,ServerReply,ClientCheck,ServerAccept,ClientAccept dotted
        class ClientSigns,ToServer,ToClient,ServerSigns legend
        class ServerReply,Response,ServerNonce,ServerAccept rightNote
    end
```
