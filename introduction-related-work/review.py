"""Conservative review triggers. These checks flag passages for human/agent rereading."""
import re

MEASURED = re.compile(r"\b(?:outperform(?:s|ed)?|improv(?:es|ed)|achiev(?:es|ed)|reduc(?:es|ed)|demonstrat(?:es|ed) superior)\b|优于|提升了|提高了|降低了|取得了",re.I)
NOVELTY = re.compile(r"\b(?:first ever|no (?:prior|previous) (?:study|work|research)|never been (?:explored|studied))\b|全球首创|国内外尚无|首次提出|从未有研究",re.I)
NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?\s*(?:%|‰)?")
def extra_checks(claim,attached,sources):
    text=claim['text'];role=claim['role'];problems=[]
    own=[e for e in attached if sources[e['source']]['role']=='own']
    if re.search(r"\b(?:we (?:introduce|propose|present|develop|demonstrate)|our (?:method|study|model|design))\b|本(?:文|研究)(?:提出|开发|设计|发现|证明)",text,re.I) and not own:
        problems.append("First-person method or finding requires own-source evidence")
    if role=='contribution':
        own_text=' '.join(e['quote'] for e in own)
        for term,pattern in [('efficiency',r'efficien|efficacy per|效率'),('latency',r'latenc|时延|延迟'),('memory',r'memory|内存|显存')]:
            if re.search(pattern,text,re.I) and not re.search(pattern,own_text,re.I):
                problems.append('Unverified evaluation dimension: '+term)
        is_result=claim.get('outcome') or MEASURED.search(text)
        if is_result and not any(e.get('kind')=='result' for e in own):
            problems.append('Own performance statement lacks own results; narrow to design or supply the result')
        evidence=' '.join(e['quote'] for e in own)
        for n in NUM.findall(text):
            if n.strip().replace(' ','') not in {x.strip().replace(' ','') for x in NUM.findall(evidence)}:
                problems.append('Check own-source numeric value: '+n.strip())
    if role=='gap' and NOVELTY.search(text):
        problems.append('Global novelty or absence claim requires a defined search; narrow scope to verified evidence')
    return problems
