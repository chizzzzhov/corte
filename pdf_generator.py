"""
PDF generator for corte. booking confirmations.
"""
import io, qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                 Table, TableStyle, HRFlowable, Image)

TEXT   = colors.HexColor("#1a1a1a")
GREY   = colors.HexColor("#6b6b6b")
BORDER = colors.HexColor("#cccccc")

TERMS = (
    "If air carriage is provided for hereon, this document must be exchanged for a ticket and at such time prior to "
    "departure as may be required by the rules and regulations of the carrier to whom the document is directed. "
    "If this document is issued in respect to baggage, the passenger must also have a passenger ticket and baggage "
    "check, since this document is not the baggage check described by Article 4 of The Hague Protocol or The Warsaw "
    "Convention as amended by the Hague Protocol, 1955 or the Baggage Identification Tag described by Article 3 of "
    "the Montreal Convention 1999. This document and any carriage or services for which it provides are subject to "
    "the currently effective and applicable tariffs, conditions of carriage, rules and regulations of the issuer and "
    "of the carrier to whom it is directed and of any carrier performing carriage or services under the ticket or "
    "tickets issued in exchange for this order, and to all the terms and conditions under which non-air carriage "
    "services are arranged, offered or provided, as well as the laws of the country wherein these services are "
    "arranged, offered or provided. In issuing this document, the issuer acts only as agent for the carrier or "
    "carriers furnishing the carriage or the person arranging or supplying the services described hereon and the "
    "issuer shall not be liable for any loss, injury, damage or delay which is occasioned by such carrier or person. "
    "The honouring carrier or person providing services reserves the right to obtain authorisation from the issuing "
    "carrier prior to honouring this document. The use of the term issuer, carrier or person includes all owners, "
    "subsidiaries and affiliates of such issuer, carrier or person and any person with whom such issuer, carrier or "
    "person has contracted to perform the carriage or services provided for hereon. The acceptance of this document "
    "by the person named on the face hereof, or by the person purchasing this document on behalf of such named "
    "person, shall be deemed to be consent to and acceptance by such person or persons of these conditions."
)
SITE_URL = "https://travel.freecorte.website"

def _make_qr(url):
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=4, border=2)
    qr.add_data(url); qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO(); img.save(buf, format="PNG"); buf.seek(0)
    return buf

def _s(fontName, fontSize, bold=False, color=TEXT, align=TA_LEFT):
    return ParagraphStyle("s", fontName=("Helvetica-Bold" if bold else fontName),
                          fontSize=fontSize, leading=fontSize*1.45,
                          textColor=color, alignment=align, spaceAfter=0, spaceBefore=0)

def generate_pdf(reservation_code, first_name, last_name, passport,
                 flights, return_flights=None, price="0.00", currency="EUR"):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                            leftMargin=18*mm, rightMargin=18*mm,
                            topMargin=14*mm, bottomMargin=14*mm)
    W = A4[0] - 36*mm

    S = {
        "tiny":  _s("Helvetica",      6,  color=GREY),
        "small": _s("Helvetica",      7.5),
        "smB":   _s("Helvetica-Bold", 7.5),
        "body":  _s("Helvetica",      8),
        "bodyB": _s("Helvetica-Bold", 8),
        "h1":    _s("Helvetica-Bold", 10),
        "h2":    _s("Helvetica-Bold", 9),
        "code":  _s("Courier-Bold",   11),
        "site":  _s("Helvetica",      7,  color=GREY, align=TA_CENTER),
        "termsH":_s("Helvetica-Bold", 8),
        "terms": _s("Helvetica",      6.5),
    }

    def p(style, text): return Paragraph(text, style)

    def route_summary(segs):
        if not segs: return ""
        return f"{segs[0].get('dep_city','').upper()} — {segs[-1].get('arr_city','').upper()}"

    def first_date(segs): return segs[0].get("dep_date","") if segs else ""
    def last_date(segs):  return segs[-1].get("arr_date","") if segs else ""

    all_segs = list(flights) + (list(return_flights) if return_flights else [])
    trip_start = first_date(flights)
    trip_end   = last_date(return_flights if return_flights else flights)
    trip_route = route_summary(all_segs)

    verify_url = f"{SITE_URL}/verify/{reservation_code}"
    qr_rl = Image(_make_qr(verify_url), width=28*mm, height=28*mm)

    # ── HEADER ──
    hdr = Table([[
        p(S["h1"], f"<b>TRIP</b>  {trip_start} &gt; {trip_end}"),
        p(S["h1"], trip_route),
    ]], colWidths=[W*.5, W*.5])
    hdr.setStyle(TableStyle([
        ("ALIGN",(1,0),(1,0),"RIGHT"),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("TOPPADDING",(0,0),(-1,-1),0),("BOTTOMPADDING",(0,0),(-1,-1),0),
    ]))

    # price line
    price_line = f"TOTAL PRICE: {currency} {price} (included taxes)"

    # ── PAX BLOCK ──
    pax = Table([[
        [p(S["small"],"PREPARED FOR:"),
         p(S["code"], f"{last_name.upper()}/{first_name.upper()}"),
         p(S["bodyB"],f"RESERVATION CODE: {reservation_code}"),
         p(S["body"], "FULL PAYMENT"),
         p(S["body"], price_line)],
        qr_rl,
    ]], colWidths=[W*.72, W*.28])
    pax.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"TOP"),("ALIGN",(1,0),(1,0),"RIGHT"),
        ("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4),
        ("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),0),
    ]))

    # ── FLIGHT TABLE ──
    prefix_map = {"TK":"Turkish Airlines","VY":"Vueling","IB":"Iberia",
                  "FR":"Ryanair","U2":"easyJet","SU":"Aeroflot","W6":"Wizz Air"}

    def flight_table(seg):
        dc = seg.get("dep_code","").upper(); ac = seg.get("arr_code","").upper()
        fn = seg.get("flight_no","").upper()
        airline = prefix_map.get("".join(c for c in fn if c.isalpha())[:2], "Airline")
        left = [p(S["bodyB"],f"FLIGHT<br/><b>{fn}</b>"), Spacer(1,4),
                p(S["small"],f"AIRLINE: {airline.upper()}"),
                p(S["small"],"CLASS: ECONOMY"), p(S["small"],"STATUS: CONFIRMED")]
        dep  = [p(S["h2"],f"<b>{dc}</b>"), p(S["tiny"],seg.get("dep_city","").upper()),
                Spacer(1,6), p(S["smB"],"Departure:"),
                p(S["small"],f"{seg.get('dep_date','')}<br/>{seg.get('dep_time','')}")]
        arr  = [p(S["h2"],f"<b>{ac}</b>"), p(S["tiny"],seg.get("arr_city","").upper()),
                Spacer(1,6), p(S["smB"],"Arrival:"),
                p(S["small"],f"{seg.get('arr_date','')}<br/>{seg.get('arr_time','')}")]
        right= [p(S["small"],f"AIRCRAFT:<br/>{seg.get('aircraft','').upper()}"),
                Spacer(1,4), p(S["small"],"STOPS:<br/>0"),
                Spacer(1,4), p(S["small"],"MEALS:<br/>INCLUDED")]
        t = Table([[left,dep,arr,right]], colWidths=[W*.27,W*.24,W*.24,W*.25])
        t.setStyle(TableStyle([
            ("VALIGN",(0,0),(-1,-1),"TOP"),
            ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),
            ("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),
            ("LINEAFTER",(0,0),(2,0),.5,BORDER),("BOX",(0,0),(-1,-1),.8,BORDER),
        ]))
        return t

    def pax_row(fn, ln, ppt):
        t = Table([
            [p(S["tiny"],"Passenger Name:"), p(S["tiny"],"Passport:"),
             p(S["tiny"],"Seats:"),          p(S["tiny"],"Booking:")],
            [p(S["smB"],f"{ln.upper()}/{fn.upper()}"), p(S["small"],ppt),
             p(S["small"],"CHECK-IN REQUIRED"),        p(S["small"],"CONFIRMED")],
        ], colWidths=[W*.30,W*.22,W*.26,W*.22])
        t.setStyle(TableStyle([
            ("BOX",(0,0),(-1,-1),.5,BORDER),("LINEAFTER",(0,0),(2,1),.5,BORDER),
            ("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3),
            ("LEFTPADDING",(0,0),(-1,-1),5),("RIGHTPADDING",(0,0),(-1,-1),5),
            ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#f5f5f5")),
        ]))
        return t

    story = []
    story += [hdr, HRFlowable(width=W, thickness=1, color=BORDER, spaceAfter=6, spaceBefore=4),
              pax, HRFlowable(width=W, thickness=.5, color=BORDER, spaceAfter=8, spaceBefore=4)]

    for seg in flights:
        story += [flight_table(seg), Spacer(1,4)]
    story.append(pax_row(first_name, last_name, passport))
    story.append(Spacer(1,6))

    if return_flights:
        story += [HRFlowable(width=W, thickness=.5, color=BORDER, spaceAfter=6, spaceBefore=4),
                  p(S["h1"],"RETURN JOURNEY"), Spacer(1,4)]
        for seg in return_flights:
            story += [flight_table(seg), Spacer(1,4)]
        story += [pax_row(first_name, last_name, passport), Spacer(1,6)]

    story += [Spacer(1,10), p(S["termsH"],"TERMS AND CONDITIONS"),
              Spacer(1,3), p(S["terms"],TERMS), Spacer(1,10), p(S["site"],SITE_URL)]

    doc.build(story)
    return buf.getvalue()