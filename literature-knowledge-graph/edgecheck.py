"""Check which endpoints a predicate links, with separate review of table comparisons."""
import re
from decimal import Decimal

ACTIVE={
 "stores":r"\b(?:stores?|stored|records?|recorded)\b|储存|存储|记录",
 "provides":r"\bprovid(?:e|es|ed)\b|提供",
 "includes":r"\b(?:includ(?:e|es|ed)|contain(?:s|ed)?)\b|包含|包括",
 "uses":r"\b(?:us(?:e|es|ed|ing)|employ(?:s|ed)?|adopt(?:s|ed)?|incorporat(?:es|ed)|rel(?:y|ies) on|based (?:solely )?on|built (?:with|on)|requires?)\b|使用|采用|基于|依赖",
 "evaluated_on":r"\b(?:evaluated|tested|benchmarked|validated) (?:on|using|with|against)\b|在.{0,40}(?=上(?:评估|测试|验证))|测试于",
 "measured_by":r"\b(?:measured (?:by|using|with)|evaluated (?:by|using)|scored|achiev(?:es|ed)|attain(?:s|ed)|obtain(?:s|ed))\b|以.{0,30}(?=衡量)|取得|达到",
 "has_result":r"\b(?:yield(?:s|ed)?|achiev(?:es|ed)|attain(?:s|ed)|reach(?:es|ed)|obtain(?:s|ed)|result(?:s|ed) in)\b|取得|达到|得到",
 "outperforms":r"\b(?:outperform(?:s|ed)?|beat(?:s)?|surpass(?:es|ed)?|(?:better|faster|more accurate) than)\b|优于|超过|胜过",
 "compared_with":r"\b(?:compared (?:with|to|against)|versus|vs\.)|相比|比较",
 "associated_with":r"\b(?:associated with|correlat(?:ed|es) with|related to)\b|相关|关联",
 "supports":r"\b(?:supports?|supported|corroborat(?:es|ed))\b|支持|印证",
 "contradicts":r"\b(?:contradicts?|contradicted|conflicts? with|inconsistent with)\b|矛盾|相悖",
 "reported_by":r"\b(?:reported|described|documented) by\b|由.{0,30}(?=报告|报道)",
}
PASSIVE={
 "uses":r"\b(?:used|employed|adopted|incorporated) by\b",
 "outperforms":r"\b(?:outperformed|beaten|surpassed) by\b",
 "supports":r"\bsupported by\b","contradicts":r"\bcontradicted by\b",
}
NEG=re.compile(r"\b(?:not|never|neither|cannot|failed to|didn.t|doesn.t|wasn.t|isn.t)\b|没有|并未|未曾|并非|不(?:使用|采用|优于|支持|依赖)|未(?:使用|采用|优于|评估|支持)",re.I)
HEDGE=re.compile(r"\b(?:may|might|could|possibly|hypothesi[sz]\w*|propose to|plan to)\b|可能|推测|有望|拟采用",re.I)
ATTRIBUTION=re.compile(r"\b(?:prior|previous|earlier) (?:work|studies|research|authors?)\b|\baccording to\b|\bet al\.?(?:\s*\(\d{4}\))?\s+(?:report|show|found)|据.{0,15}报道|已有研究|前人研究",re.I)
def labels(n):return sorted(set([n["label"],*n.get("aliases",[])]),key=len,reverse=True)
def occurrences(token,text):
    # Short ASCII identifiers should match complete identifiers (e.g. BERT vs RoBERTa).
    left=r"(?<![A-Za-z0-9_])" if re.match("[A-Za-z0-9_]",token[:1]) else ""
    right=r"(?![A-Za-z0-9_])" if re.match("[A-Za-z0-9_]",token[-1:]) else ""
    return list(re.finditer(left+re.escape(token)+right,text))
def spans(node,s):
    return [m.span() for name in labels(node) for m in occurrences(name,s)]
def clauses(text):
    return re.split(r"(?<=[!?。！？;；])\s*|(?<=[.])\s+(?=[A-Z])|\bwhereas\b|\bwhile\b|\bbut\b|然而|但是",text)
def matching(left,right,rel,part):
    ls,rs=spans(left,part),spans(right,part)
    if not ls or not rs:return False
    def between(cues,first,second):
        return any(a[1]<=m.start() and m.end()<=b[0] for m in cues for a in first for b in second)
    inverse=list(re.finditer(PASSIVE[rel],part,re.I)) if rel in PASSIVE else []
    if inverse and between(inverse,rs,ls):return True
    forward=[m for m in re.finditer(ACTIVE[rel],part,re.I) if not any(x.start()<=m.start()<x.end() for x in inverse)]
    if between(forward,ls,rs):return True
    # Chinese evaluative constructions place the predicate after the dataset or metric.
    if rel in ("evaluated_on","measured_by","associated_with","compared_with"):
        for a in ls:
            for b in rs:
                if a[1]>b[0]: continue
                middle,tail=part[a[1]:b[0]],part[b[1]:b[1]+18]
                if rel=="evaluated_on" and "在" in middle and re.match(r"(?:上|中)(?:进行)?(?:评估|测试|验证)",tail):return True
                if rel=="measured_by" and "以" in middle and re.match("衡量|评估",tail):return True
                if rel in ("associated_with","compared_with") and ("与" in middle or "和" in middle) and re.match("相关|关联" if rel=="associated_with" else "比较|相比",tail):return True
    return False
def table_win(left,right,edge,quotes):
    calc=edge.get("comparison")
    if not isinstance(calc,dict) or not edge.get("condition"):return False
    metric=calc.get("metric","");direction=calc.get("better")
    if not metric or not any(metric in q for q in quotes) or direction not in ("higher","lower"):return False
    signal=r"higher is better|越高越好|↑" if direction=="higher" else r"lower is better|越低越好|越小越好|↓"
    unit=calc.get("unit")
    if not isinstance(unit,str) or not unit or not any(metric in q and unit in q and re.search(signal,q,re.I) for q in quotes):return False
    if not any(edge["condition"] in q for q in quotes):return False
    vals=[]
    for field,node in (("left",left),("right",right)):
        raw=str(calc.get(field,"")).strip()
        if not re.fullmatch(r"[-+]?\d+(?:\.\d+)?",raw):return False
        # Require a unique value in each cited source row or explicitly quoted cell with its row label.
        if not any(spans(node,q) and re.findall(r"(?<![\w.])[-+]?\d+(?:\.\d+)?(?![\w.])",q)==[raw] for q in quotes):return False
        vals.append(Decimal(raw))
    return vals[0]>vals[1] if direction=="higher" else vals[0]<vals[1]
QUANTITY=re.compile(r"(?<![\w.])([-+−]?\d+(?:\.\d+)?)(?:[ \t]*(°[CF]|℃|℉|%|‰|kHz|MHz|Hz|ms|mm|cm|kg|mL|min|[KCFsgm])(?![A-Za-z]))?(?!\w|\.\d)")
def quantities(text):
    return {(m[1].replace("−","-"),(m[2] or "").replace("℃","°C").replace("℉","°F")) for m in QUANTITY.finditer(text)}
def scoped(condition,statement):
    given=quantities(statement)
    return all(any(v==n and (not unit or unit==u) for v,u in given) for n,unit in quantities(condition))
def guard(left,right,edge,refs):
    quotes=[r["quote"] for r in refs];basis=edge.get("basis","direct");rel=edge["type"]
    if not all(any(spans(n,q) for q in quotes) for n in (left,right)):
        raise ValueError("Endpoint absent from evidence as a complete term")
    if rel=="source_relation":
        phrase=edge.get("predicate_phrase","")
        if not isinstance(phrase,str) or not phrase.strip() or not edge.get("rationale","").strip():
            raise ValueError("Source-worded relation requires a verbatim predicate phrase and a claim-specific rationale")
        if not re.search(r"[A-Za-z\u3400-\u9fff]",phrase) or phrase.strip().lower() in {"and","or","with","in","of","as","versus","vs","和","与","及","、"}:
            raise ValueError("Co-occurrence alone cannot specify a directed predicate")
        for q in quotes:
            for part in clauses(q):
                condition=str(edge.get("condition","")).strip()
                if condition and condition.casefold() not in part.casefold():continue
                if basis=="direct" and (NEG.search(part) or HEDGE.search(part) or ATTRIBUTION.search(part)):continue
                for m in re.finditer(re.escape(phrase),part):
                    if any(l[1]<=m.start()<=m.end()<=r[0] for l in spans(left,part) for r in spans(right,part)) and scoped(edge.get("condition",""),part):return
        raise ValueError("Predicate and both directed endpoints must occur in one supporting clause")
    if basis=="inference":
        if not str(edge.get("rationale","")).strip():raise ValueError("Inference needs premises and a rationale")
        return
    numbers=r"(?<![\w.])[-+]?\d+(?:\.\d+)?(?:%|‰)?(?![\w.])"
    claimed=set(re.findall(numbers,str(edge.get("condition",""))))
    if claimed-set(re.findall(numbers," ".join(quotes))):raise ValueError("Numeric condition absent from cited evidence")
    if rel=="outperforms" and not edge.get("condition"):raise ValueError("Comparison needs stated scope")
    if rel=="outperforms" and table_win(left,right,edge,quotes):return
    for q in quotes:
        for part in clauses(q):
            if NEG.search(part) or HEDGE.search(part) or basis=="direct" and ATTRIBUTION.search(part):continue
            if scoped(str(edge.get("condition","")),part) and matching(left,right,rel,part):return
    raise ValueError("No supported affirmative predicate in this direction and attribution layer; verify clause, antecedent or table")
