"""Render concise query answers with document-specific evidence locators."""
def render(answers,graph):
    names={k:v["file"] for k,v in graph["documents"].items()}
    def evidence(doc,ref):
        label=(str(ref["source_id"])+" · "+str(ref.get("paragraph_id") or ref.get("source_path"))) if ref.get("source_id") else ("p."+str(ref["page"])+" · "+ref["anchor"])
        return f'{names.get(doc,doc)} · {label} [{ref["start"]},{ref["end"]}) — {ref["quote"]}'
    def relation(edge):
        subj=graph["nodes"][edge["source"]]["label"];obj=graph["nodes"][edge["target"]]["label"]
        scope=f' ({edge["condition"]})' if edge.get("condition") else ""
        line=f'- {subj} → {edge.get("predicate_phrase") or edge["type"]} → {obj}{scope} [{edge["basis"]}]'
        return [line,*["  - "+evidence(edge["document"],r) for r in edge["evidence"]]]
    lines=["# 查询结果",""]
    for i,item in enumerate(answers,1):
        q,result=item["question"],item["result"]
        lines.extend([f'## {i}. '+str(q.get("question") or q.get("entity") or q.get("measurement",{}).get("entity","Query")),"",result["status"],""])
        if "difference" in result:lines.extend([f'{result["operation"]} = {result["difference"]} ({result["unit"]})',""])
        for obs in result.get("observations",[]):
            lines.extend([f'- {obs["label"]} · {obs["column"]} = **{obs["raw"]}**', '  - '+evidence(obs["document"],obs["header"]), '  - '+evidence(obs["document"],obs["row"])])
        for edge in result.get("edges",[]):lines.extend(relation(edge))
        for path in result.get("paths",[]):
            lines.append("**证据路径**")
            for edge in path:lines.extend(relation(edge))
        if result["status"]=="ambiguous_entity":
            for n in result.get("nodes",[]):lines.append(f'- {n["label"]} · {names[n["document"]]} · {n["id"]}')
        for key in ("boundary","reason"):
            if result.get(key):lines.append(str(result[key]))
        for reason in result.get("unresolved",[]):lines.append(f'- {reason.get("paper","")} · {reason.get("row","")} / {reason.get("column","")}: {reason.get("raw","")} ({reason.get("reason","")})')
        for source in result.get("examined_sources",[]):lines.append(f'- {source["file"]} · {source.get("source_id") or source["pages"]}')
        lines.append("")
    return "\n".join(lines)+"\n"
