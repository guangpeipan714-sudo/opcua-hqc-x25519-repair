```mermaid
---
config:
  theme: base
  themeVariables:
    fontFamily: "Arial, sans-serif"
    fontSize: "21px"
    primaryTextColor: "#162f46"
    lineColor: "#335775"
  flowchart:
    htmlLabels: true
    diagramPadding: 0
    wrappingWidth: 480
  themeCSS: |
    .cluster rect { x: 0; y: 0; width: 1000px; height: 572px; fill: white !important; stroke: none !important; }
    .cluster-label, .label rect, .nodeLabel br { display: none !important; }
    .node { --w: 414px; --h: 84px; --tint: #f1f6fc; --line: #90afcf; --ink: #174673; --paper: var(--tint); }
    .node.replay { --tint: #eff8f6; --line: #7cb6aa; --ink: #0c625e; }
    .node rect.basic { x: 0; y: 0; width: var(--w); height: var(--h); rx: 10px; ry: 10px; fill: var(--paper) !important; stroke: var(--line) !important; stroke-width: 1.7px !important; filter: none !important; }
    .label { transform: none !important; }
    .node foreignObject { width: var(--w) !important; height: var(--h) !important; overflow: visible; }
    .node foreignObject div { width: 100% !important; max-width: none !important; height: 100% !important; display: flex !important; flex-direction: column; justify-content: center; text-align: center !important; white-space: nowrap !important; }
    .nodeLabel, .nodeLabel p { font: 21px/30px Arial, sans-serif !important; color: #1b344a !important; margin: 0; padding: 0; }
    .nodeLabel b, .nodeLabel span { display: block; }
    .nodeLabel b { font-size: 22px; color: var(--ink); }
    .nodeLabel i { font: italic 24px "Times New Roman", serif; }
    .nodeLabel sub { font-size: 72%; line-height: 0; }
    .nodeLabel .math { font: 23px/30px "Times New Roman", serif; }
    .node.lane { --w: 484px; --h: 564px; --paper: transparent; }
    .node.lane rect.basic { rx: 14px; ry: 14px; stroke-width: 1.3px !important; }
    .node.lane .label div { justify-content: flex-start; }
    .lane .nodeLabel b { font-size: 26px; line-height: 72px; }
    .node.final { --h: 112px; --paper: var(--ink); --line: var(--ink); }
    .node.final b, .node.final span { color: white !important; }
    .node.pass, .node.reject { --w: 197px; }
    .node.reject { --ink: #913c34; --line: #c48d81; --paper: #fff5f1; }
    .node.reject b, .node.reject span { color: #82372f !important; }
    .node.left { transform: translate(4px, 4px); }
    .node.right { transform: translate(512px, 4px); }
    .node.transaction { transform: translate(39px, 76px); }
    .node.request { transform: translate(39px, 193px); }
    .node.transcript { transform: translate(39px, 310px); }
    .node.confirm { transform: translate(39px, 432px); }
    .node.envelope { transform: translate(547px, 76px); }
    .node.replayKey { transform: translate(547px, 193px); }
    .node.store { transform: translate(547px, 310px); }
    .node.pass { transform: translate(547px, 432px); }
    .node.reject { transform: translate(764px, 432px); }
    .edgePaths path { stroke-width: 2.4px !important; stroke: #335d89 !important; marker-end: none !important; fill: #335d89 !important; }
    .edgePaths path:nth-child(n+4) { stroke: #267870 !important; fill: #267870 !important; }
    .edgePaths path:nth-child(1) { d: path("M246 160 V188 M241 182 L246 190 L251 182 Z"); }
    .edgePaths path:nth-child(2) { d: path("M246 277 V305 M241 299 L246 307 L251 299 Z"); }
    .edgePaths path:nth-child(3) { d: path("M246 394 V427 M241 421 L246 429 L251 421 Z"); }
    .edgePaths path:nth-child(4) { d: path("M754 160 V188 M749 182 L754 190 L759 182 Z"); }
    .edgePaths path:nth-child(5) { d: path("M754 277 V305 M749 299 L754 307 L759 299 Z"); }
    .edgePaths path:nth-child(6) { d: path("M754 394 V411 M754 411 H645 M645 411 V427 M640 421 L645 429 L650 421 Z"); }
    .edgePaths path:nth-child(7) { d: path("M754 411 H863 M863 411 V427 M858 421 L863 429 L868 421 Z"); }
---
flowchart TB
    subgraph Page[" "]
        Binding["<b>Transcript binding</b>"]:::left
        Replay["<b>Persistent replay detection</b>"]:::right

        A["<b>Request transaction <i>A</i></b><span>Type, oldChannelId, RequestId</span>"]:::transaction
        Q["<b>Request digest <i>Q</i></b><span class='math'>URI, fp<sub>C</sub>, fp<sub>S</sub>, <i>A</i>, <i>E</i><sub>C</sub></span>"]:::request
        TH["<b>Transcript digest TH</b><span class='math'><i>Q</i>, <i>B</i>, <i>N</i><sub>S</sub>, <i>c</i><sub>H</sub>, pk<sub>S</sub></span>"]:::transcript
        Tag["<b>Server confirmation</b><span>Derive <i>K</i><sub>conf</sub> from MS and TH</span><span>Compute <i>τ</i><sub>S</sub> over TH</span>"]:::confirm
        A --> Q --> TH --> Tag

        Input["<b>Client envelope and fingerprints</b><span class='math'><i>E</i><sub>C</sub>, fp<sub>C</sub>, fp<sub>S</sub></span>"]:::envelope
        RK["<b>Replay key RK</b><span>Independent of RequestId</span>"]:::replayKey
        File["<b>Check RK in the locked store</b><span>Reload 32-byte keys on restart</span>"]:::store
        New["<b>New key</b><span>Append RK</span><span>Proceed after sync</span>"]:::pass
        Seen["<b>Duplicate</b><span>Reject request</span>"]:::reject
        Input --> RK --> File
        File --> New
        File --> Seen

        class Binding,Replay lane
        class Replay,Input,RK,File,New replay
        class Tag,New,Seen final
    end
```
