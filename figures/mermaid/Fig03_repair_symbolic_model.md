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
    .cluster rect { x: 0; y: 0; width: 1000px; height: 1113.125px; fill: white !important; stroke: none !important; }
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
    .edgePaths path { stroke: black !important; stroke-width: 1px !important; fill: none !important; marker-end: none !important; }
    g.edgeLabel { --align: center; }
    .atClient { transform: translate(157.5px, 3.9px) !important; --w: 155px; --h: 61.1px; --row: 61.1px; }
    .atClientEnd { transform: translate(203px, 1082.9px) !important; --w: 64px; --h: 19.5px; --row: 19.5px; }
    .atServer { transform: translate(687.5px, 3.9px) !important; --w: 155px; --h: 61.1px; --row: 61.1px; }
    .atServerEnd { transform: translate(733px, 1082.9px) !important; --w: 64px; --h: 19.5px; --row: 19.5px; }
    .atClientTrust { transform: translate(99px, 79.3px) !important; --w: 272px; --h: 37.7px; --row: 37.7px; }
    .atServerTrust { transform: translate(629px, 79.3px) !important; --w: 272px; --h: 37.7px; --row: 37.7px; }
    .row .fit29 { transform: scaleX(0.91313); }
    .atClientStart { transform: translate(26px, 139.1px) !important; --w: 418px; --h: 133.25px; --row: 26.65px; }
    .row .fit35 { transform: scaleX(0.85808); }
    .edgePaths path:nth-child(1) { d: path("M235 308.1 H274 M726 308.1 H765 M765 308.1 L756.7 300.95 V315.25 Z") !important; fill: black !important; stroke-width: .88px !important; }
    g.edgeLabel:nth-child(1) { transform: translate(274px, 286.5px) !important; --w: 452px; --h: 41.6px; --row: 20.8px; --align: center; }
    .row .fit48 { transform: scaleX(0.99346); }
    .atServerRound { transform: translate(528px, 340.6px) !important; --w: 466px; --h: 275.47px; --row: 21.19px; }
    .row .fit60 { transform: scaleX(0.88629); }
    .edgePaths path:nth-child(2) { d: path("M765 647.4 H726 M274 647.4 H235 M235 647.4 L243.3 640.25 V654.55 Z") !important; fill: black !important; stroke-width: .88px !important; }
    g.edgeLabel:nth-child(2) { transform: translate(274px, 625.8px) !important; --w: 452px; --h: 41.6px; --row: 20.8px; --align: center; }
    .atClientFinish { transform: translate(6px, 682.5px) !important; --w: 456px; --h: 171.6px; --row: 21.45px; }
    .atServerFinish { transform: translate(594px, 682.5px) !important; --w: 342px; --h: 29.9px; --row: 29.9px; }
    .row .fit81 { transform: scaleX(0.92537); }
    .edgePaths path:nth-child(3) { d: path("M235 893.1 H765 M765 893.1 L756.7 885.95 V900.25 Z") !important; fill: black !important; stroke-width: .88px !important; }
    g.edgeLabel:nth-child(3) { transform: translate(250px, 863.4px) !important; --w: 500px; --h: 24px; --row: 24px; --align: center; }
    .atDataAcceptS { transform: translate(608px, 912.6px) !important; --w: 314px; --h: 46.28px; --row: 23.14px; }
    .row .fit88 { transform: scaleX(0.92537); }
    .edgePaths path:nth-child(4) { d: path("M765 998.4 H235 M235 998.4 L243.3 991.25 V1005.55 Z") !important; fill: black !important; stroke-width: .88px !important; }
    g.edgeLabel:nth-child(4) { transform: translate(250px, 968.7px) !important; --w: 500px; --h: 24px; --row: 24px; --align: center; }
    .atDataAcceptC { transform: translate(77px, 1017.9px) !important; --w: 316px; --h: 46.28px; --row: 23.14px; }
    .edgePaths path:nth-child(5) { d: path("M235 65 V1082.9") !important; }
    .edgePaths path:nth-child(6) { d: path("M765 65 V1082.9") !important; }
---
flowchart TB
    subgraph Page[" "]
        Client["<span class='row'>ClientRound (C)</span>"]:::atClient
        ClientEnd[" "]:::atClientEnd
        Server["<span class='row'>ServerRound (S)</span>"]:::atServer
        ServerEnd[" "]:::atServerEnd
        ClientTrust["<span class='row'>RSA: rskC, rpkC; trusts rpkS</span>"]:::atClientTrust
        ServerTrust["<span class='row'>RSA: rskS, rpkS; trusts rpkC</span>"]:::atServerTrust

        ClientStart["<span class='row'>Fresh nc and X25519 scalar a</span>
            <span class='row hqc'>Fresh HQC key hk; export hp(hk)</span>
            <span class='row'>q = (mode, oldid, rid, ec)</span>
            <span class='row bind fitted'><em class='fit29'>qhash = requestHash(uri, rpkC, rpkS, mode, oldid, rid, ec)</em></span>
            <span class='row strong'>event ClientStart(rpkC, rpkS, q)</span>"]:::atClientStart
        Client -->|"<span class='row fitted'><em class='fit35'><b>OPN Req.</b> = [hq, rsaenc((q, sig((hq, q), rskC)), rpkS, encRand)]</em></span>
            <span class='row'>hq = (reqtag, uri, rpkC, rpkS, oldid)</span>"| Server
        ServerRound["<span class='row'>(q, sigq) = rsadec(eq, rskS); verify(sigq, rpkC) = (hq, q)</span>
            <span class='row'>Match header, mode, channel and check g > previousg</span>
            <span class='row bind'>Recompute qhash; derive replaykey</span>
            <span class='row'>Hold replayLock, reject duplicate or insert replaykey</span>
            <span class='row strong'>event ServerRequest(rpkC, rpkS, q)</span>
            <span class='row hqc'>ct = hct(hpkC, rho); h = hss(hpkC, rho)</span>
            <span class='row'>x = shared(apub, b); fresh ns and tok</span>
            <span class='row bind fitted'><em class='fit48'>ms = shakeMS(masterdomain, h, x); th = transcriptHash(...)</em></span>
            <span class='row bind'>confkey = shakeConf(confirmKeyDomain, ms, th)</span>
            <span class='row bind'>serverProof = mac((confirmTagDomain, th), confkey)</span>
            <span class='row'>r = (id, tok, rid, es); es carries qhash and serverProof</span>
            <span class='row strong'>event ServerResponse(rpkC, rpkS, r)</span>
            <span class='row strong'>event ServerKey(rpkC, rpkS, q, r, ms)</span>"]:::atServerRound
        Server -->|"<span class='row fitted'><em class='fit60'><b>OPN Rsp.</b> = [hr, rsaenc((r, sig((hr, r), rskS)), rpkC, encRand)]</em></span>
            <span class='row'>hr = (rsptag, uri, rpkS, rpkC, id)</span>"| Client
        ClientFinish["<span class='row'>(r, sigr) = rsadec(er, rskC); verify(sigr, rpkS) = (hr, r)</span>
            <span class='row'>Match rid, channel, generation and qhash</span>
            <span class='row hqc'>h = hdec(ct, hk)</span>
            <span class='row'>x = shared(bpub, a)</span>
            <span class='row bind'>Recompute ms, th and confkey; verify serverProof</span>
            <span class='row strong'>event ClientResponse(rpkC, rpkS, r)</span>
            <span class='row strong'>event ClientKey(rpkC, rpkS, q, r, ms)</span>
            <span class='row bind'>Derive both directional key blocks</span>"]:::atClientFinish
        ServerFinish["<span class='row bind'>Derive both directional key blocks</span>"]:::atServerFinish

        Client -->|"<span class='row fitted strong'><em class='fit81'>New-token MSG (c2s) with context and protected data</em></span>"| Server
        DataAcceptS["<span class='row'>Verify c2s MAC; match (id, tok, g)</span>
            <span class='row'>event DataAcceptS(context, m)</span>"]:::atDataAcceptS
        Server -->|"<span class='row fitted strong'><em class='fit88'>New-token MSG (s2c) with context and protected data</em></span>"| Client
        DataAcceptC["<span class='row'>Verify s2c MAC; match (id, tok, g)</span>
            <span class='row'>event DataAcceptC(context, m)</span>"]:::atDataAcceptC

        Client --- ClientEnd
        Server --- ServerEnd

        class Client,Server actorBox
        class ClientEnd,ServerEnd stopBar
    end
```
