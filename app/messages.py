"""Plain warnings. They are written in advance, so they are instant and never invented."""

TEXT = {
    "large_amount": {
        "en": "This is a very large amount.",
        "hi": "यह बहुत बड़ी रकम है।"},
    "large_to_new_receiver": {
        "en": "You have never paid this person, and the amount is large.",
        "hi": "आपने इस व्यक्ति को पहले कभी पैसे नहीं भेजे, और रकम बड़ी है।"},
    "far_above_usual": {
        "en": "This is far more than you usually send.",
        "hi": "यह आपकी आम तौर पर भेजी जाने वाली रकम से बहुत ज़्यादा है।"},
    "many_payments_quickly": {
        "en": "You are sending many payments very quickly.",
        "hi": "आप बहुत जल्दी-जल्दी कई भुगतान कर रहे हैं।"},
    "receiver_looks_like_mule": {
        "en": "This account is receiving money from many people and passing it on.",
        "hi": "इस खाते में कई लोगों से पैसा आ रहा है और आगे भेजा जा रहा है।"},
    "unusual_pattern": {
        "en": "This payment looks different from normal ones.",
        "hi": "यह भुगतान सामान्य भुगतानों से अलग दिखता है।"},
    "reported_account": {
        "en": "This account has been confirmed as used in a scam. The payment is blocked.",
        "hi": "इस खाते का धोखाधड़ी में इस्तेमाल होना पक्का हुआ है। भुगतान रोक दिया गया है।"},
}
ADVICE = {
    "en": "Police, banks and government officers never ask you to send money to stay safe. "
          "Stop and talk to someone you trust. To report fraud, call 1930.",
    "hi": "पुलिस, बैंक या सरकारी अधिकारी कभी भी सुरक्षित रहने के लिए पैसे भेजने को नहीं कहते। "
          "रुकिए और किसी भरोसेमंद व्यक्ति से बात कीजिए। धोखाधड़ी की शिकायत के लिए 1930 पर कॉल करें।",
}


def warning(reasons, language="en"):
    if not reasons:
        return []
    language = language if language in ADVICE else "en"
    return [TEXT[r][language] for r in reasons if r in TEXT] + [ADVICE[language]]
