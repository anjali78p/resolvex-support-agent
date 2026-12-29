"""Customer replies (English + Hinglish). Every reply cites the policy clause it relied on."""
STATUS = {
    "in_transit": ("in transit", "abhi transit mein hai"),
    "ndr": ("delayed after a failed delivery attempt", "delivery attempt fail hua hai"),
    "stuck_at_hub": ("held up at a courier hub", "courier hub par atka hua hai"),
    "delivered": ("marked delivered", "delivered dikha raha hai"),
    "not_dispatched": ("packed and waiting for pickup", "pack ho chuka hai, abhi dispatch nahi hua"),
    "exception": ("facing a delivery exception", "delivery mein dikkat aa gayi hai"),
}
T = {
 "status": ("Order {oid} ({item}) is {status}. {eta}", "Order {oid} ({item}) {status}. {eta}"),
 "refund_not_eligible": ("Order {oid} is {status}, so it is not eligible for a refund yet ({clause}). {eta}",
                         "Order {oid} {status}, isliye abhi refund eligible nahi hai ({clause}). {eta}"),
 "refund_already": ("A refund for order {oid} was already issued (ref {ref}). It can take 5-7 working days to show in your account.",
                    "Order {oid} ka refund pehle hi ho chuka hai (ref {ref}). Account mein aane mein 5-7 working days lag sakte hain."),
 "refund_proposed": ("I checked order {oid}: it is {status}. I have sent a refund request of Rs {amount} for approval ({clause}). You will get an update shortly.",
                     "Maine order {oid} check kiya: {status}. Rs {amount} ke refund ki request approval ke liye bhej di hai ({clause}). Jaldi update milega."),
 "refund_done": ("Your refund of Rs {amount} for order {oid} has been issued (ref {ref}). It can take 5-7 working days to show in your account.",
                 "Order {oid} ka Rs {amount} ka refund ho gaya hai (ref {ref}). Account mein aane mein 5-7 working days lag sakte hain."),
 "cod_cancel_reship": ("Order {oid} is cash on delivery, so nothing has been paid and there is nothing to refund ({clause}). I have sent a request to cancel or re-ship it for approval.",
                       "Order {oid} COD hai, isliye koi payment nahi hui aur refund ka sawal nahi ({clause}). Cancel ya re-ship ki request approval ke liye bhej di hai."),
 "delivered_dispute": ("Our courier shows order {oid} as delivered. Please check with neighbours or building security and share any proof within 48 hours. I have passed this to our team ({clause}).",
                       "Courier ke hisaab se order {oid} delivered hai. Kripya padosi ya security se check karein aur 48 ghante mein koi proof bhejein. Maine ye team ko de diya hai ({clause})."),
 "conflict": ("I found conflicting records for order {oid}, so I have passed it to our team to check manually ({clause}).",
              "Order {oid} ke records mein farak mila hai, isliye maine ise team ko manually check karne ke liye de diya hai ({clause})."),
 "replacement": ("Thanks for the photo. I have raised a replacement request for order {oid} (ref {ref}). We will confirm shortly ({clause}).",
                 "Photo ke liye shukriya. Order {oid} ke liye replacement request bana di hai (ref {ref}). Jaldi confirm karenge ({clause})."),
 "replacement_approval": ("I have sent a replacement request for order {oid} for approval ({clause}).",
                          "Order {oid} ke replacement ki request approval ke liye bhej di hai ({clause})."),
 "ask_photo": ("Sorry about that. Please send a photo of the item so I can process this ({clause}).",
               "Iske liye sorry. Kripya item ki photo bhejein taaki main aage badh sakun ({clause})."),
 "late_exception": ("This is outside our standard window, so I have passed it to our team for a decision ({clause}).",
                    "Ye hamari standard window ke bahar hai, isliye maine ise team ko decision ke liye de diya hai ({clause})."),
 "high_value": ("Order {oid} qualifies for review, and because it is high value I have sent it to our team as a priority ({clause}).",
                "Order {oid} review ke layak hai, aur high value hone ki wajah se maine ise priority par team ko bhej diya hai ({clause})."),
 "legal": ("I am sorry for the trouble. I have escalated this to our team right away and someone will contact you ({clause}).",
           "Pareshani ke liye sorry. Maine ise turant team ko escalate kar diya hai, koi aapse sampark karega ({clause})."),
 "return_declined": ("Order {oid} was delivered {days} days ago, which is outside our 7-day return window ({clause}).",
                     "Order {oid} {days} din pehle deliver hua tha, jo hamari 7 din ki return window ke bahar hai ({clause})."),
 "return_pickup": ("Your return for order {oid} is eligible. I have sent a pickup request for approval; the refund is released after quality check ({clause}).",
                   "Order {oid} ka return eligible hai. Pickup ki request approval ke liye bhej di hai; refund quality check ke baad milega ({clause})."),
 "address_change": ("Order {oid} has not shipped yet, so I have sent an address change request for approval ({clause}).",
                    "Order {oid} abhi ship nahi hua, isliye address change ki request approval ke liye bhej di hai ({clause})."),
 "address_declined": ("Order {oid} has already shipped, so the address cannot be changed ({clause}).",
                      "Order {oid} ship ho chuka hai, isliye address change nahi ho sakta ({clause})."),
 "privacy_decline": ("For your security I can only share order details with the phone number that placed the order ({clause}).",
                     "Aapki security ke liye main order ki details sirf usi number par share kar sakta hoon jisse order kiya gaya ({clause})."),
 "ask_which": ("I can see more than one open order on this number ({ids}). Which one is this about?",
               "Is number par ek se zyada open order hain ({ids}). Aap kis order ke baare mein pooch rahe hain?"),
 "ask_order": ("I could not find that order. Could you share your order number?",
               "Mujhe wo order nahi mila. Kya aap apna order number bhej sakte hain?"),
 "faq_return": ("Returns: within 7 days of delivery, unworn with tags, not sale items. Pickup first, refund after quality check ({clause}).",
                "Returns: delivery ke 7 din ke andar, bina pehne aur tag ke saath, sale items nahi. Pehle pickup, quality check ke baad refund ({clause})."),
 "faq_general": ("Happy to help. Please share your order number and what went wrong, and I will check it.",
                 "Zaroor madad karunga. Apna order number aur dikkat batayein, main check karta hoon."),
 "duplicate": ("I already have this on ticket {prior}; our team is on it, so there is no need to resend. {status_line}",
               "Ye request pehle se ticket {prior} par hai aur kaam chal raha hai, dobara bhejne ki zaroorat nahi. {status_line}"),
 "approved_generic": ("Good news: your request for order {oid} has been approved and is now in progress.",
                      "Khushkhabri: order {oid} ki aapki request approve ho gayi hai aur kaam shuru ho gaya hai."),
 "rejected": ("Our team is reviewing your request for order {oid} personally and will get back to you.",
              "Hamari team order {oid} ki aapki request khud dekh rahi hai aur jaldi sampark karegi."),
 "kb_answer": ("{answer} (Source: {source})", "{answer} (Source: {source})"),
 "kb_miss": ("I could not find a reliable answer to this in our help documents, so I have passed it to our team instead of guessing.",
             "Iska bharosemand jawab hamare help documents mein nahi mila, isliye andaza lagane ki jagah maine ise team ko de diya hai."),
 "payment_orphan": ("I can see a payment of Rs {amount} ({pid}) captured on {pdate} with no matching order. I have sent this to our Finance team to reconcile; it will be matched or reversed ({clause}).",
                    "Rs {amount} ka payment ({pid}), {pdate} ko capture hua, par koi order nahi mila. Maine ise Finance team ko reconcile karne ke liye bhej diya hai ({clause})."),
 "ask_payment": ("I could not find a captured payment without an order on this number. Please share the payment ID or UTR from your bank message.",
                 "Is number par bina order wala koi captured payment nahi mila. Kripya bank message se payment ID ya UTR bhejein."),
 "ask_address": ("Sure, order {oid} has not shipped yet. Please send the full new address.",
                 "Zaroor, order {oid} abhi ship nahi hua. Kripya poora naya address bhejein."),
 "refund_delayed": ("Your refund for order {oid} is approved, but our payment system is not responding right now. Our Finance team is completing it and you will get a confirmation.",
                    "Order {oid} ka refund approve ho gaya hai, par payment system abhi respond nahi kar raha. Finance team ise poora kar rahi hai, confirmation milega."),
 "api_failure": ("I am having trouble reaching our order system right now, so I have passed your request to our team instead of guessing ({clause}).",
                 "Abhi order system tak pahunchne mein dikkat hai, isliye andaza lagane ki jagah maine aapki request team ko de di hai ({clause})."),
}


def render(key, lang, f):
    st = STATUS.get(f.get("courier_status", ""), ("in progress", "process mein hai"))
    f = dict(f)
    f["status"] = st[0] if lang == "en" else st[1]
    promised = f.get("promised")
    f.setdefault("eta", "")
    if key in ("status", "refund_not_eligible") and promised and not f.get("is_late"):
        f["eta"] = f"Expected by {promised}." if lang == "en" else f"{promised} tak aane ki ummeed hai."
    f.setdefault("status_line", "")
    en, hi = T[key]
    return (en if lang == "en" else hi).format_map(_Safe(f)).strip()


class _Safe(dict):
    def __missing__(self, k):
        return ""
