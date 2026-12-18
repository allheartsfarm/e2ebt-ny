"""Generate one readable SVG per BPMN process, no personal case data."""
import argparse,html,importlib.util,math
from pathlib import Path
s=importlib.util.spec_from_file_location("survivor_compiler",Path(__file__).with_name("compile.py"))
C=importlib.util.module_from_spec(s);s.loader.exec_module(C)
def render(p):
    nodes=p["nodes"]; cols=3; w=1050; cellw=340; cellh=150
    pos={k:(20+(i%cols)*cellw,70+(i//cols)*cellh) for i,k in enumerate(nodes)}
    height=90+math.ceil(len(nodes)/cols)*cellh
    e=html.escape
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {height}" role="img"><title>{e(p["title"])}</title><rect width="100%" height="100%" fill="#fff"/><text x="20" y="38" font-family="sans-serif" font-size="24" font-weight="bold">{e(p["title"])}</text>']
    import textwrap
    for k,n in nodes.items():
        x,y=pos[k]; lines=textwrap.wrap(n["title"],36)[:4]
        parts.append(f'<rect x="{x}" y="{y}" width="315" height="134" rx="8" stroke="#64748b" fill="#f8fafc"/><text x="{x+12}" y="{y+20}" font-family="monospace" font-size="11" fill="#475569">{e(k+" · "+n["role"])}</text>')
        for i,line in enumerate(lines): parts.append(f'<text x="{x+12}" y="{y+42+16*i}" font-family="sans-serif" font-size="13">{e(line)}</text>')
        targets=[f["targetRef"] for f in p["flows"] if f["sourceRef"]==k]
        for i,line in enumerate(textwrap.wrap("Next: "+", ".join(targets),47)[:2]): parts.append(f'<text x="{x+12}" y="{y+113+13*i}" font-family="monospace" font-size="10" fill="#0369a1">{e(line)}</text>')
    return "".join(parts)+"</svg>"
def main():
    a=argparse.ArgumentParser();a.add_argument("output",type=Path);args=a.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    for k,p in C.compile_model()["processes"].items(): (args.output/(k+".svg")).write_text(render(p))
if __name__=="__main__": main()
