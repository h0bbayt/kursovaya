import re
from urllib.parse import quote

from django import template

register = template.Library()
RULES = "https://www.consultant.ru/document/cons_doc_LAW_2709/"
SECTIONS = {
    "1": "5894b193fda5648afe1c1a5e70c028f25cd29099",
    "2": "a4b879c29ebc2ff9a56a0595499b6eb2dce7980e",
    "3": "367c97a177672081a40df5256f7b2150d8ff81c6",
    "4": "1736bcf22f8e05f9d3db535f6d084651bad887a4",
    "5": "ebac29ce89bbf83c3390095a126a259f746a0cb8",
    "6": "4b7a10a56ed37080fc96999db5f3db6f3aa58cc6",
    "7": "5db7d611e491cc10d20b0f33c6152a6a12b6e298",
    "8": "2fdfa8559de67744dab415a31c1f987bc016016b",
    "9": "d08dbb6ef3956314fd36b1d54a9393598f057acf",
    "10": "803907f6876a655f77995888208488d4bfccf247",
    "11": "00933a31260a2f952961558c8915b2304c0d37a5",
    "12": "59ded54942baa2143676e12b31244b0cb7ada00d",
    "13": "74cbe820904f4f8ce76047ddbd81d14c8b953d3e",
    "14": "7c45508e360f5b7b8ae1443d73feb01f52a6199d",
    "15": "30652b56dc31f25e043cecc891a1b6c6d342b564",
    "16": "b9ffeb1a48b4e34db166a077afffcd010f54ccc0",
    "17": "4a197256b71d80d3468ba394e252f791d3066874",
    "18": "1d225b4fe43aaefac2b8f54fc0579d997cc402bc",
    "19": "97740763b8b2b6482c476391e6a2f5fff4204809",
    "20": "882fa5c9619bb53e0aedce5214dbc06abd8a5a12",
    "21": "d2a59b4261d79be841e0f1ce86cb9e7bf4ee4c1a",
    "22": "e001362573f4cd17ff27d65968c83cd423459ada",
    "23": "9f6f60efaee3994438e38b50a90595abfaaaf5a2",
    "24": "b11240808fefa9a32c03b5b7c81829af379a790e",
    "25": "ced1ad72806ca0d929b75e26e599a52658f1b76f",
    "26": "7b01aa9740914678364b723c355a6cdbfd54727a",
}
POINT = re.compile(
    r"(?:пункт\w*|пп?\.)\s*(\d+(?:\.\d+)+)(?!\d|\.\d)",
    re.IGNORECASE,
)


@register.simple_tag
def rule_links(explanation):
    links = []
    numbers = dict.fromkeys(POINT.findall(explanation or ""))
    for number in numbers:
        section = SECTIONS.get(number.split(".", 1)[0])
        if section:
            url = f"{RULES}{section}/#:~:text={quote(number + '.')}"
            links.append((f"Пункт {number} ПДД", url))
    return links or [("Открыть Правила дорожного движения", RULES)]
