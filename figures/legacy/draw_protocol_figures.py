"""Draw editable English diagrams for the OPC UA Repair manuscript.

Run: python draw_protocol_figures.py OUTPUT_DIRECTORY
Only the Python standard library is required. Reference for visual grammar:
Paul, Scheible and Wiemer, doi:10.3233/JCS-210037, Figs. 1, 2 and 8.
Coordinates, diagrams and protocol annotations are authored here.
"""
from html import escape
from pathlib import Path
import argparse

WIDTH = 1000
WORD_WIDTH_PT = 5813999 / 12700
C, D, S = 164, 504, 844
BLACK, WHITE, FINE = "#000000", "#ffffff", "#777777"
HQC, HYBRID = "#ffeeaa", "#e3dedb"
ENCRYPT, FRAME = "8.3 3.4 1.8 3.4", "1.05 1.75"
SIGN = "3 3"
ROWS = ("Message header", "Security header", "Sequence header",
        "Message body", "Padding", "RSA signature")
NAMES = (
    "Fig01_conventional_opcua_handshake.svg",
    "Fig02_repair_handshake.svg",
    "Fig03_repair_symbolic_model.svg",
)
SYMBOLS = {
    "N_C": '<tspan font-style="italic">N</tspan>'
           '<tspan baseline-shift="sub" font-size="72%">C</tspan>',
    "N_S": '<tspan font-style="italic">N</tspan>'
           '<tspan baseline-shift="sub" font-size="72%">S</tspan>',
    "P_SHA256": 'P<tspan baseline-shift="sub" font-size="72%">SHA-256</tspan>',
}


class Drawing:
    def __init__(self, i, height, title, description):
        self.i, self.h, self.title, self.description = i, height, title, description
        self.elements = []

    def put(self, s):
        self.elements.append(s)

    def text(self, x, y, s, *, pt=13.4, align="start", bold=False):
        label = escape(s)
        for symbol, svg in SYMBOLS.items():
            label = label.replace(symbol, svg)
        self.put(f'<text x="{x:g}" y="{y:g}" font-size="{pt:g}"'
                 f' text-anchor="{align}" font-weight="{700 if bold else 400}">'
                 f'{label}</text>')

    def rect(self, x, y, w, h, *, fill=WHITE, edge="none", stroke=0.8, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.put(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}"'
                 f' fill="{fill}" stroke="{edge}" stroke-width="{stroke:g}"{d}/>')

    def line(self, x, y, u, v, *, stroke=0.96, dash=None, edge=BLACK):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.put(f'<line x1="{x:g}" y1="{y:g}" x2="{u:g}" y2="{v:g}"'
                 f' stroke="{edge}" stroke-width="{stroke:g}"{d}/>')

    def triangle(self, end, y, right):
        tail = end - 8.3 if right else end + 8.3
        self.put(f'<path d="M {end:g},{y:g} {tail:g},{y-5.5:g} '
                 f'{tail:g},{y+5.5:g} Z" fill="{BLACK}"/>')

    def actors(self, actors, end, *, cap_w=67, cap_h=16):
        for x, name, w in actors:
            self.line(x, 50, x, end, stroke=1.0)
            self.rect(x-w/2, 3, w, 47, edge=BLACK, stroke=1.06)
            self.text(x, 31.2, name, pt=14.1, align="middle", bold=True)
            self.rect(x-cap_w/2, end, cap_w, cap_h, fill=BLACK)

    def frame(self, y, bottom, name, label_x, label_w):
        # Place the phase name directly in a break in the dotted upper edge.
        self.line(2, y, label_x-label_w/2, y, dash=FRAME, stroke=0.78)
        self.line(label_x+label_w/2, y, 998, y, dash=FRAME, stroke=0.78)
        for x in (2, 998):
            self.line(x, y, x, bottom, dash=FRAME, stroke=0.78)
        self.line(2, bottom, 998, bottom, dash=FRAME, stroke=0.78)
        self.text(label_x, y+4.25, name, pt=13.2, align="middle", bold=True)

    def message(self, start, end, y, name, *, at=None, align="middle", gap=None,
                offset=9):
        left, right = sorted((start, end))
        if gap:
            a, b = gap
            assert left < a < b < right
            self.line(left, y, a, y)
            self.line(b, y, right, y)
        else:
            self.line(start, y, end, y)
        self.triangle(end, y, end > start)
        if at is None:
            at = (start+end)/2
        self.text(at, y-offset, name, pt=13.6, align=align, bold=True)

    def model_arrow(self, start, end, y, tag, term, header, *, box_w=452):
        left, right = sorted((start, end))
        mid = (start+end)/2
        self.line(left, y, mid-box_w/2, y)
        self.line(mid+box_w/2, y, right, y)
        self.triangle(end, y, end > start)
        self.put(f'<text x="{mid:g}" y="{y-4:g}" font-size="13.4"'
                 f' text-anchor="middle"><tspan font-weight="700">{escape(tag)}</tspan>'
                 f'{escape(term)}</text>')
        self.text(mid, y+12, header, pt=13.0, align="middle")

    def card(self, x, y, w, entries, *, row=21, pt=13.4, align="start",
             edge=FINE, border=0.73, dashed=False, grid=False, nested_from=None):
        """Draw one contiguous note. Row fills can be changed independently."""
        h = row*len(entries)
        self.rect(x, y, w, h)
        for i, value in enumerate(entries):
            label, fill, *weight = (value, WHITE) if isinstance(value, str) else value
            if fill != WHITE:
                self.rect(x, y+i*row, w, row, fill=fill)
            if (grid and i > 0) or i == nested_from:
                self.line(x, y+i*row, x+w, y+i*row, stroke=0.58, edge=FINE)
            pad = 15 if nested_from is not None and i >= nested_from else 6
            tx = x+pad if align == "start" else (x+w-pad if align == "end" else x+w/2)
            self.text(tx, y+i*row+row/2+pt*0.35, label, pt=pt, align=align,
                      bold=bool(weight and weight[0]))
        self.rect(x, y, w, h, fill="none", edge=edge, stroke=border,
                  dash=FRAME if dashed else None)

    def stack(self, *, x, y, side, calls, scope_y):
        """Attach a PDU stack to its OPN arrow, and fan out selected rows."""
        w, rh = 126, 21.2
        sign_x, enc_x = (x-5.2, x-11.3) if side == "request" else (x+w+5.2, x+w+11.3)
        self.card(x, y, w, ROWS, row=rh, pt=13.15,
                  align="start" if side == "request" else "end", grid=True)
        self.line(sign_x, y+0.6, sign_x, y+rh*5-0.5, dash=SIGN, stroke=1.25)
        self.line(enc_x, y+rh*2+0.5, enc_x, y+rh*6-0.5, dash=ENCRYPT, stroke=1.25)
        for n, bx, by, bw, brh, fields, nested_from in calls:
            row_y = y+rh*(n+0.5)
            if side == "request":
                self.line(x+w, row_y, bx, row_y, edge=FINE, stroke=0.72)
            else:
                self.line(bx+bw, row_y, x, row_y, edge=FINE, stroke=0.72)
            self.card(bx, by, bw, fields, row=brh, pt=13.1,
                      align="start" if side == "request" else "end", nested_from=nested_from)
        if side == "request":
            captions = [(x, "Client RSA signature", SIGN), (x+123, "Encrypt to server", ENCRYPT)]
        else:
            captions = [(x+w-224, "Encrypt to client", ENCRYPT), (x+w-101, "Server RSA signature", SIGN)]
        for left, title, dash in captions:
            self.text(left, scope_y, title, pt=11.7)
            self.line(left, scope_y+5, left+91, scope_y+5, dash=dash, stroke=1.22)

    def write(self, out):
        name = NAMES[self.i-1]
        # Match the physical scale at which the PDF is placed in the Word manuscript.
        hpt = WORD_WIDTH_PT*self.h/WIDTH
        xml = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {self.h}"'
            f' width="{WORD_WIDTH_PT:.8f}pt" height="{hpt:.8f}pt" role="img"'
            ' aria-labelledby="title description">',
            f'<title id="title">{escape(self.title)}</title>',
            f'<desc id="description">{escape(self.description)}</desc>',
            '<g fill="#000000" font-family="Arial, sans-serif">',
            f'<rect width="{WIDTH}" height="{self.h}" fill="{WHITE}"/>',
            *self.elements, '</g>', '</svg>', '',
        ]
        (out/name).write_bytes("\n".join(xml).encode("utf-8"))


def discovery(d, end):
    d.actors(((C, "OPC UA Client", 159), (D, "DiscoveryEndpoint", 160),
              (S, "OPC UA Server", 159)), end)
    d.message(C, D, 85, "GetEndpoints Request", at=C+26, align="start")
    d.message(D, C, 126, "GetEndpoints Response", at=D-25, align="end")


def conventional():
    d = Drawing(1, 573.333, "Conventional OPC UA security handshake",
                "Basic256Sha256 discovery and OpenSecureChannel. The message stacks "
                "show the conventional RSA signature and encryption spans.")
    d.frame(149, 546, "OpenSecureChannel", 676, 151)
    discovery(d, 554)
    d.card(6, 154, 196, ["Verify server certificate", "Generate client nonce N_C"],
           row=21, dashed=True)

    d.message(C, S, 222.5, "OpenSecureChannel Request", at=192, align="start",
              gap=(183, 318), offset=15)
    d.stack(x=192, y=214.5, side="request", scope_y=355, calls=[
        (1, 345, 236, 132, 21, ["Client certificate"], None),
        (3, 345, 273.5, 150, 20, ["Request type: ISSUE", "Requested lifetime", "Client nonce N_C"], None),
    ])
    d.card(757, 250, 237, ["Verify client certificate", "Decrypt request",
                           "Verify RSA signature", "Generate N_S and assign token",
                           "Derive c2s and s2c via P_SHA256"],
           row=20, align="end", dashed=True)
    d.message(S, C, 387.5, "OpenSecureChannel Response", at=816, align="end",
              gap=(690, 831), offset=15)
    d.stack(x=690, y=379.5, side="response", scope_y=525, calls=[
        (3, 531, 433.7, 132, 20, ["SecurityToken", "Server nonce N_S"], None),
    ])
    d.card(6, 412, 235, ["Decrypt response", "Verify RSA signature",
                           "Derive c2s and s2c via P_SHA256"],
           row=21, dashed=True)
    return d


def repair():
    d = Drawing(2, 896.667, "Repair OpenSecureChannel and token transition",
                "HQC-128 and X25519 are carried inside the nonce ByteStrings of the "
                "conventional RSA-protected OPN body. A new-token MSG follows in each direction.")
    d.frame(147, 669, "OpenSecureChannel (ISSUE or RENEW)", 697, 267)
    d.frame(677, 868, "New-token MSG", 697, 132)
    discovery(d, 877)
    d.card(6, 153, 279, [
        "Verify server certificate; select Repair policy",
        ("Generate HQC key pair", HQC),
        "Generate X25519 key pair",
        "Generate N_C and advance generation g",
        ("Bind Q and record pending RequestId", HYBRID),
    ], row=20, dashed=True)
    d.message(C, S, 286, "OpenSecureChannel Request", at=192, align="start",
              gap=(182, 318), offset=15)
    d.stack(x=192, y=278, side="request", scope_y=450, calls=[
        (1, 340, 300, 143, 20, ["Client certificate"], None),
        (3, 340, 337.4, 156, 18.8, [
            "Type, mode and lifetime", "clientNonce (HOPN)", "Header (g) and N_C",
            ("HQC public key", HQC), "X25519 public key",
        ], 2),
    ])
    d.card(700, 298, 294, [
        "Verify client certificate and RSA protection",
        "Check HOPN, generation and nonce",
        ("Recompute request digest Q", HYBRID),
        "Reserve replay key RK and sync to disk",
        ("Encapsulate HQC", HQC),
        "Generate X25519 key and derive shared secret",
        ("Derive MS and allocate the new SecurityToken", HYBRID),
        "Generate server nonce N_S",
        ("Derive TH and server confirmation MAC", HYBRID),
    ], row=17.8, pt=13.15, align="end", dashed=True)
    d.message(S, C, 490, "OpenSecureChannel Response", at=816, align="end",
              gap=(690, 831), offset=15)
    d.stack(x=690, y=482, side="response", scope_y=646, calls=[
        (3, 513, 505.9, 155, 17.5, [
            "SecurityToken", "serverNonce (HOPN)", "Header (g) and N_S",
            ("HQC ciphertext", HQC), "X25519 public key",
            ("Request digest Q", HYBRID), ("Confirmation MAC", HYBRID),
        ], 2),
    ])
    d.card(6, 506, 277, [
        "Verify RSA protection",
        "Match and consume pending RequestId",
        "Check status, ChannelId and TokenId",
        ("Parse HOPN; verify generation and Q", HYBRID),
        ("Decapsulate HQC", HQC),
        "Derive X25519 shared secret",
        ("Derive MS and TH; verify server MAC", HYBRID),
        "Reject reused nonce; install new c2s keys",
        "Enter OPEN",
    ], row=16.9, pt=13.1, dashed=True)
    d.message(C, S, 712, "First c2s MSG with the new TokenId", at=C+25, align="start")
    d.card(690, 723, 304, ["Install new c2s and s2c keys",
                            "Verify MSG and confirm the client"],
           row=19.8, align="end", dashed=True)
    d.message(S, C, 790, "First s2c MSG with the new TokenId", at=S-26, align="end")
    d.card(6, 803, 261, ["Install new s2c keys",
                           "Verify MSG and confirm the server"],
           row=19.8, dashed=True)
    return d


def model():
    d = Drawing(3, 856.25, "Symbolic Repair model and correspondence events",
                "The two model roles exchange OPN and MSG over public net. Event labels "
                "mark where the archived correspondence queries attach. These queries were not run.")
    c, s = 235, 765
    d.actors(((c, "ClientRound (C)", 155), (s, "ServerRound (S)", 155)), 833,
             cap_w=64, cap_h=15)
    d.card(99, 61, 272, ["RSA identity skC, pkC; trusts pkS"], row=29, align="middle")
    d.card(629, 61, 272, ["RSA identity skS, pkS; trusts pkC"], row=29, align="middle")
    d.card(26, 107, 418, [
        "Fresh nc and X25519 scalar a",
        ("Fresh HQC key hk; export hp(hk)", HQC),
        "q = (mode, oldid, rid, ec)",
        ("qhash = requestHash(uri, pkC, pkS, mode, oldid, rid, ec)", HYBRID),
        ("event ClientStart(pkC, pkS, q)", WHITE, True),
    ], row=20.5, align="middle")
    d.model_arrow(c, s, 237, "OPN Req.", " = [hq, rsaenc((q, sig((hq, q), skC)), pkS, encRand)]",
                  "hq = (reqtag, uri, pkC, pkS, oldid)")
    d.card(528, 262, 466, [
        "(q, sigq) = rsadec(eq, skS); verify(sigq, pkC) = (hq, q)",
        "Match header, mode and channel; require g > previousg",
        ("Recompute qhash; derive replaykey", HYBRID),
        "Under replayLock, reject a seen replaykey or insert it",
        ("event ServerRequest(pkC, pkS, q)", WHITE, True),
        ("ct = hct(hpkC, rho); h = hss(hpkC, rho)", HQC),
        "x = shared(apub, b); fresh ns and tok",
        ("ms = shakeMS(masterdomain, h, x); th = transcriptHash(...)", HYBRID),
        ("confkey = shakeConf(confirmKeyDomain, ms, th)", HYBRID),
        ("serverProof = mac((confirmTagDomain, th), confkey)", HYBRID),
        "r = (id, tok, rid, es); es carries qhash and serverProof",
        ("event ServerResponse(pkC, pkS, r)", WHITE, True),
        ("event ServerKey(pkC, pkS, q, r, ms)", WHITE, True),
    ], row=16.3, pt=13.1, align="middle")
    d.model_arrow(s, c, 498, "OPN Rsp.", " = [hr, rsaenc((r, sig((hr, r), skS)), pkC, encRand)]",
                  "hr = (rsptag, uri, pkS, pkC, id)")
    d.card(6, 525, 456, [
        "(r, sigr) = rsadec(er, skC); verify(sigr, pkS) = (hr, r)",
        "Match rid, channel, generation and qhash",
        ("h = hdec(ct, hk)", HQC),
        "x = shared(bpub, a)",
        ("Recompute ms, th and confkey; verify serverProof", HYBRID),
        ("event ClientResponse(pkC, pkS, r)", WHITE, True),
        ("event ClientKey(pkC, pkS, q, r, ms)", WHITE, True),
        ("Derive c2s and s2c key blocks from context", HYBRID),
    ], row=16.5, pt=13.1, align="middle")
    d.card(594, 525, 342, [
        ("Derive c2s and s2c key blocks from context", HYBRID),
    ], row=23, align="middle")
    d.message(c, s, 687, "New-token MSG (c2s): context and CBC-protected payload")
    d.card(608, 702, 314, [
        "Verify c2s MAC; match (id, tok, g)",
        "event DataAcceptS(context, m)",
    ], row=17.8, align="middle")
    d.message(s, c, 768, "New-token MSG (s2c): context and CBC-protected payload")
    d.card(77, 783, 316, [
        "Verify s2c MAC; match (id, tok, g)",
        "event DataAcceptC(context, m)",
    ], row=17.8, align="middle")
    return d


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=Path("SVG"))
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    for d in (conventional(), repair(), model()):
        d.write(args.output)


if __name__ == "__main__":
    main()
