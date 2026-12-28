# Assemble the sampled module diagrams and placement overlays in an offline page.
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from lxml import etree, html

from instruction import Trace, module_view, ns, story
from motion import HERE, Plate


def node(parent, tag, text=None, **attributes):
    item = etree.SubElement(parent, tag, **attributes)
    if text is not None:
        item.text = str(text)
    return item


def build_player(maps, traces):
    template = html.fromstring((HERE/"player.html").read_text(encoding="utf-8"))
    pages = template.get_element_by_id("scenes")
    defs = template.get_element_by_id("routing")
    for depth, board, path in zip((6,7), maps, traces, strict=True):
        trace = Trace(path,depth)
        steps = {s.name:s for s in story(trace)}
        layer_id = f"routing-{depth}"
        group = node(defs,"g",id=layer_id)
        for color,geometry in board.layers:
            node(group,"path",d=geometry,fill="none",stroke=color,**{"stroke-width":"4.8"})
        for i,(event,bits,_,_) in enumerate(board.slots):
            step = steps[event.stage]
            if trace.cycle[step.name] != event.cycle or int(bits,2) != event.value:
                raise ValueError("RTL and gate observations disagree")
            scene=node(pages,"section",id=f"v{depth}-{i}",hidden="hidden",
                       **{"class":"scene","data-stage":step.name,"data-cycle":str(event.cycle)})
            card=node(scene,"div",**{"class":"logic"})
            heading=node(card,"header")
            node(heading,"h2",step.title)
            node(heading,"span",f"{step.name}    第 {event.cycle} 拍")
            art=module_view(step,depth==6,-1,None)
            diagram=etree.fromstring(art.svg().encode("utf-8"))
            diagram.set("role","img")
            diagram.set("aria-label",f"{step.title}，{step.operation}，{step.result}")
            card.append(diagram)
            fields=node(card,"dl")
            for label,content in [("输入",step.source),("处理",step.operation),("输出",step.result)]:
                node(fields,"dt",label)
                node(fields,"dd",content)
            edge=node(card,"div",**{"class":"capture"})
            node(edge,"b","下一上升沿   "+ns(trace.edge(event.cycle))+" ns")
            node(edge,"p",step.handoff)
            panel=node(scene,"div",**{"class":"physical"})
            drawing=Plate(642,"#101B2A",width=540)
            board.plot(drawing,37,53,i,layer_id)
            plan=etree.fromstring(drawing.svg().encode("utf-8"))
            plan.set("role","img")
            plan.set("aria-label",f"{event.signal} 的实际走线，采样值 {event.value}")
            panel.append(plan)
    data=html.tostring(template,encoding="utf-8",doctype="<!doctype html>")
    output=HERE/"build"/"CPU117-LW.html"
    output.parent.mkdir(exist_ok=True)
    output.write_bytes(data)
    with ZipFile(HERE.parents[1]/"docs"/"CPU117-LW.zip","w") as bundle:
        bundle.writestr(ZipInfo(output.name,(2026,12,28,0,0,0)),data,compress_type=ZIP_DEFLATED,compresslevel=9)
    print("Offline comparison",len(data),"bytes")
