"""Fixed response-language preference. No arbitrary text enters developer instructions."""
LANGUAGES={
'en-US':'English','es-ES':'Spanish','fr-FR':'French','de-DE':'German','pt-BR':'Brazilian Portuguese','it-IT':'Italian','nl-NL':'Dutch','sv-SE':'Swedish','da-DK':'Danish','nb-NO':'Norwegian Bokmal','fi-FI':'Finnish','pl-PL':'Polish','cs-CZ':'Czech','sk-SK':'Slovak','ro-RO':'Romanian','hu-HU':'Hungarian','el-GR':'Greek','tr-TR':'Turkish','uk-UA':'Ukrainian','ru-RU':'Russian','ar-SA':'Arabic','he-IL':'Hebrew','fa-IR':'Persian','hi-IN':'Hindi','bn-BD':'Bengali','ur-PK':'Urdu','zh-CN':'Simplified Chinese','zh-TW':'Traditional Chinese','ja-JP':'Japanese','ko-KR':'Korean','vi-VN':'Vietnamese','th-TH':'Thai','id-ID':'Indonesian','ms-MY':'Malay','fil-PH':'Filipino','sw-KE':'Swahili'}
def response_language(locale):
    if locale is None:return ''
    if not isinstance(locale,str) or locale not in LANGUAGES:raise ValueError('Unsupported locale preference.')
    return ' Default response language: '+LANGUAGES[locale]+'. If the user explicitly requests a different language, follow that request.'
