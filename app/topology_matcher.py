"""Logic Topology x Domain Family Classifier, Scorer & Cross-Domain Guard.

Prevents semantic/domain mismatches in both Design Prototype matching and Open-Access
academic reference search (e.g., matching a smart-home voice companion edge-privacy
system against spatial transcriptomics / single-cell molecular biology figures).
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Tuple

LOGGER = logging.getLogger("scifigure.topology")


def _kw(spec: str) -> List[Tuple[str, float]]:
    out: List[Tuple[str, float]] = []
    for item in spec.split("|"):
        part = item.strip()
        if part:
            term, _, w = part.rpartition(":")
            out.append((term.strip().lower(), float(w) if w else 3.0))
    return out


# 7 Canonical Logic Topologies
CANONICAL_TOPOLOGIES: Dict[str, Dict[str, Any]] = {
    "cyber_physical_system": {
        "label": "端-边-云 / 传感控制闭环",
        "keywords": _kw("端-边-云:5.0|端边云:5.0|边缘隐私:4.5|边缘主机:4.5|隐私主机:4.5|边缘计算:4.0|边缘:3.0|传感控制:4.5|数字孪生:4.5|微电网:4.0|物联网:4.0|低空智联:4.0|端侧:3.0|传感:2.8|闭环:2.4|控制:2.2|网关:3.0|药盒:3.2|智能家居:3.5|可穿戴:3.5|全栈系统:3.5|物理母线:3.5|透视架构:2.8|系统架构:2.8|无人机:3.0|cyber-physical:5.0|edge-cloud:5.0|edge privacy:4.5|edge computing:4.0|edge host:4.0|digital twin:4.5|microgrid:4.0|iot:3.5|smart home:3.8|wearable:3.5|sensor:2.8|actuator:3.0|closed-loop:3.0|embedded:3.0|control loop:3.2|uav:3.0|robotics:3.0|pillbox:3.2"),
        "anchors": ["cyber-physical system architecture", "edge-cloud computing schematic", "IoT sensor control loop diagram", "ambient edge device framework"],
        "adjacent": {"human_ai_dialogue", "optical_imaging_pipeline", "research_roadmap", "bitemporal_mechanism"},
    },
    "human_ai_dialogue": {
        "label": "人机交互 / 语音陪伴协同",
        "keywords": _kw("语音陪伴:6.0|人机交互:5.5|语音交互:5.5|多模态语音:5.5|陪伴系统:5.0|居家语音:5.5|家庭视觉记忆:4.8|视觉记忆:3.6|陪伴:4.2|语音:3.8|对话:4.0|居家:3.6|家庭:2.8|养老:4.0|老人:3.6|照护:3.8|打断:3.5|情感:2.8|交互:3.0|助手:3.2|药盒:3.0|主动关怀:3.8|多轮:3.2|human-ai:5.5|hci:4.8|voice companion:6.0|conversational:4.5|dialogue:4.5|speech:3.6|barge-in:4.5|ambient assisted living:5.5|eldercare:4.5|elderly care:4.5|assistive:3.5|companion:4.2|voice assistant:5.0|human-computer interaction:5.5|chatbot:3.8"),
        "anchors": ["human-AI interaction architecture", "conversational voice assistant workflow", "ambient assisted living system schematic", "multimodal HCI framework"],
        "adjacent": {"cyber_physical_system", "bitemporal_mechanism", "research_roadmap"},
    },
    "optical_imaging_pipeline": {
        "label": "光路 / 装置与成像管线",
        "keywords": _kw("光路:5.5|光学:4.5|成像:4.2|激光:4.5|透镜:4.5|定日镜:4.5|反射光谱:4.2|光传感:4.2|光谱:3.8|波导:4.2|显微:3.6|探测器:3.8|实验装置:4.0|光束:4.2|optical:4.5|optics:4.5|laser:4.5|lens:4.2|beam path:5.0|waveguide:4.5|spectroscopy:4.0|interferometer:4.5|imaging pipeline:5.0|photonic:4.2|heliostat:4.5|microscopy:3.5|light path:4.8"),
        "anchors": ["optical setup ray diagram", "imaging pipeline schematic", "photonic sensor apparatus", "laser beam path cross section"],
        "adjacent": {"cyber_physical_system", "multi_panel_stats"},
    },
    "bitemporal_mechanism": {
        "label": "双轨演进 / 时序因果机制",
        "keywords": _kw("双时间:4.5|双轨演进:5.0|双轨:3.8|时序因果:5.0|因果机制:4.5|因果:3.4|回填:3.8|账本:3.8|溯源:3.5|时间轴:3.0|双时间记忆:4.2|演化:2.8|演进:2.8|递归:2.8|bitemporal:5.5|dual-track:4.8|dual track:4.8|causal:3.8|temporal ledger:5.0|event time:4.5|ingest time:4.5|backfill:4.0|longitudinal:3.4|state transition:3.8|memory consolidation:4.0|lineage:3.2"),
        "anchors": ["bitemporal data ledger diagram", "dual-track temporal causal mechanism", "time-series state evolution schematic", "longitudinal workflow timeline"],
        "adjacent": {"human_ai_dialogue", "cyber_physical_system", "multi_panel_stats", "research_roadmap"},
    },
    "multi_panel_stats": {
        "label": "多面板统计与实验对比",
        "keywords": _kw("多面板:4.5|统计:3.2|对比:2.8|消融:4.0|基准评测:4.5|基准:3.5|评测:3.2|队列:3.5|相关矩阵:4.2|热力矩阵:4.0|柱状图:3.8|散点:3.2|箱线:3.8|聚类评估:4.0|显著性:3.6|双联:3.0|四联:3.0|九面板:3.5|多工况:3.5|排名:3.0|multi-panel:4.8|benchmark:4.0|ablation:4.2|evaluation:3.0|comparison:2.8|cohort:3.5|boxplot:4.0|violin:3.8|dumbbell:4.2|beeswarm:4.2|heatmap:3.6|correlation matrix:4.2|roc:3.5|auc:3.5|metrics:3.0|statistical:3.2"),
        "anchors": ["multi-panel quantitative comparison chart", "experimental benchmark evaluation plot", "ablation study statistical distribution", "paired metrics comparison figure"],
        "adjacent": {"bitemporal_mechanism", "research_roadmap"},
    },
    "research_roadmap": {
        "label": "课题框架 / 技术路线图",
        "keywords": _kw("技术路线:5.5|路线图:5.0|总框架:4.8|工作框架:4.8|课题框架:5.5|国自然:3.2|大创:3.0|申报书:3.5|四象限:4.0|多任务:3.8|自适应管理:4.0|总体框架:4.5|里程碑:3.8|组成框架:4.0|分支:2.8|决策树:3.5|roadmap:5.0|research framework:5.0|workflow:3.5|methodology:3.6|task 1:4.0|milestone:3.8|quadrant:3.8|proposal:3.5|overview framework:4.2|pipeline:2.6"),
        "anchors": ["research roadmap framework diagram", "multi-stage methodology workflow", "conceptual architecture overview", "grant proposal technical roadmap"],
        "adjacent": {"cyber_physical_system", "human_ai_dialogue", "bitemporal_mechanism", "multi_panel_stats"},
    },
    "bio_molecular_pathway": {
        "label": "生物分子 / 细胞与组学通路",
        "keywords": _kw("空间转录组:6.0|空间组学:6.0|单细胞:5.5|转录组:5.5|信号通路:5.5|分子机制:5.0|蛋白冠:5.5|纳米粒:5.0|纳米球:5.0|水凝胶:5.0|液态活检:5.5|蛋白结构:5.5|细胞:4.5|蛋白:4.2|基因:4.5|多肽:4.8|核酸:4.8|肿瘤:4.5|免疫:4.2|病理:4.2|切片:4.0|脑区:4.5|神经元:4.8|神经递质:4.8|皮层:4.2|小鼠脑:5.0|靶向:4.0|spatial transcriptomics:6.5|single-cell:5.8|single cell:5.8|transcriptomics:5.5|omics:5.0|proteomics:5.5|genomics:5.5|signaling pathway:5.5|molecular:4.2|protein:4.5|gene:4.5|cell:3.8|cellspa:6.5|organoid:5.8|tumor:5.0|cancer:4.8|histology:5.0|pathology:4.8|alphafold:5.8|evoformer:5.8|pairformer:5.8|rfdiffusion:5.8|nanoparticle:5.0|hydrogel:5.0|liquid biopsy:5.5|mouse brain:5.5|cortex:4.5|neuron:4.8"),
        "anchors": ["molecular signaling pathway schematic", "cellular mechanism diagram", "spatial omics biological workflow", "protein interaction illustration"],
        "adjacent": {"multi_panel_stats"},
    },
}

# 6 Domain Families
DOMAIN_FAMILIES: Dict[str, Dict[str, Any]] = {
    "cs_ai_hci": {
        "label": "计算机 / AI / 人机交互与居家",
        "keywords": _kw("语音陪伴:6.0|人机交互:5.5|家庭视觉记忆:5.5|边缘隐私:5.5|隐私主机:5.5|边缘主机:5.0|边缘计算:4.5|视觉记忆:4.5|双时间记忆:4.5|智能家居:5.0|居家:4.2|家庭:3.2|语音:4.2|陪伴:4.5|对话:4.0|药盒:3.8|养老:3.8|照护:3.6|大模型:4.5|智能体:4.5|多模态:3.2|深度学习:4.0|神经网络:4.0|计算机:4.0|算法:3.0|知识图谱:4.0|联邦学习:4.2|记忆:3.0|交互:3.2|隐私:3.8|账本:3.5|双时间:3.8|hci:5.5|human-ai:5.5|voice companion:6.0|smart home:5.0|ambient assisted living:5.5|edge privacy:5.5|edge computing:4.5|conversational:4.5|dialogue:4.2|speech:3.8|eldercare:4.2|llm:4.2|agent:3.6|computer vision:4.2|deep learning:4.0|bitemporal:4.5|database:3.8|software:3.5|system architecture:3.5"),
        "safeQueries": ["ambient assisted living smart home edge privacy architecture", "human-AI conversational voice assistant system architecture", "edge computing IoT privacy-preserving system diagram"],
    },
    "hardware_robotics_optics": {
        "label": "硬件 / 传感 / 机器人与光学",
        "keywords": _kw("微电网:5.5|低空智联:5.0|数字孪生:4.2|定日镜:5.0|光学:4.5|光路:5.0|激光:4.8|芯片:5.0|半导体:5.0|机器人:5.0|织物:4.5|弹性体:4.5|液态金属:4.8|可穿戴:4.8|戒指:4.2|指环:4.2|光传感:4.8|传感器:4.5|传感:3.8|无人机:4.8|硬件:4.5|嵌入式:4.5|电力:4.0|物理母线:4.5|源储荷:4.5|传热传质:4.5|通信:3.5|雷达:4.5|hardware:4.8|robotics:5.0|robot:4.5|textile:4.2|wearable:4.8|sensor:4.0|optical:4.5|laser:4.8|microgrid:5.5|semiconductor:5.0|uav:4.8|drone:4.5|actuator:4.5|embedded:4.2|photonic:4.5|heliostat:5.0"),
        "safeQueries": ["wearable sensor edge hardware system architecture schematic", "cyber-physical robotics optical control architecture diagram", "embedded sensor acquisition closed-loop system schematic"],
    },
    "clinical_med_device": {
        "label": "临床医学与医疗器械",
        "keywords": _kw("临床队列:5.5|临床:4.5|医院:4.5|患者:4.2|诊疗:4.5|诊断:4.0|医疗器械:5.0|数字医学:5.0|队列研究:5.0|随访:4.2|传染病:4.5|登革热:4.8|黄热病:4.8|流行病:4.8|风险预测:3.8|筛查:4.0|监护:4.0|手术:4.2|影像:3.0|clinical:4.8|digital medicine:5.5|patient:4.2|hospital:4.2|cohort:4.2|diagnostic:4.2|medical device:5.0|radiology:4.5|epidemiology:4.8|surveillance:4.0|dengue:4.8|arbovirus:4.8"),
        "safeQueries": ["clinical digital medicine workflow patient monitoring architecture", "medical device clinical study design schematic"],
    },
    "bio_omics_molecular": {
        "label": "生物医学 / 分子与空间组学",
        "keywords": _kw("空间转录组:7.0|空间组学:7.0|单细胞:6.5|转录组:6.5|蛋白冠:6.5|纳米粒:6.0|纳米球:6.0|水凝胶:6.0|液态活检:6.5|小鼠脑:6.5|人类大脑皮层:6.5|大脑皮层:6.0|神经元:6.0|神经递质:6.0|细胞:5.0|蛋白:5.0|基因:5.5|多肽:5.8|核酸:5.8|肿瘤:5.5|免疫:5.0|病理:5.5|测序:5.8|生物工程:5.5|显微影像:5.0|器官靶向:6.0|靶向:4.5|spatial transcriptomics:7.5|single-cell:6.8|single cell:6.8|transcriptomics:6.5|proteomics:6.5|genomics:6.5|omics:6.0|cellspa:7.5|mouse brain:6.8|mousebrain:6.8|cortex:5.5|neuron:5.8|neurotransmitter:6.0|organoid:6.8|tumor:6.0|tumour:6.0|cancer:5.5|histology:6.0|pathology:6.0|alphafold:6.8|evoformer:6.8|pairformer:6.8|rfdiffusion:6.8|protein:5.5|peptide:6.0|gene:5.5|cell:4.5|nanoparticle:6.0|hydrogel:6.0|liquid biopsy:6.5|pmc13814799:8.0"),
        "safeQueries": ["molecular signaling pathway single-cell omics workflow diagram", "spatial transcriptomics bioinformatics pipeline schematic"],
    },
    "earth_env_social": {
        "label": "地理生态 / 能源与社会建模",
        "keywords": _kw("海洋dem:5.5|海底:5.5|地形:4.5|气候:4.8|生态:4.5|生物多样性:5.5|行星边界:5.8|碳交易:5.5|低碳:4.5|地下水:5.5|氟化物:5.5|路网:5.0|城市:4.0|奥运:5.0|奖牌:5.0|水资源:4.8|洋流:5.0|地理:4.5|市场交易:4.5|geospatial:5.5|groundwater:5.5|fluoride:5.5|bathymetry:5.5|planetary boundaries:5.8|biodiversity:5.5|ipbes:5.8|ebv:5.5|ecology:5.0|climate:4.8|carbon:4.5|ocean:4.5|olympic:5.0"),
        "safeQueries": ["environmental geospatial energy system modeling framework", "climate ecology policy coupled model diagram"],
    },
    "general_math_stats": {
        "label": "通用数学建模与统计",
        "keywords": _kw("数学建模:5.0|美赛:4.2|国赛:4.2|聚类:4.0|轮廓系数:4.8|肘部法:4.8|决策树:4.2|因子重要性:4.5|回归:3.8|优化:3.2|预测:3.0|热力矩阵:4.2|相关矩阵:4.2|双y轴:4.2|叠层面积:4.2|脉冲功率:4.2|阶数:4.0|aic:4.2|pso:4.5|lstm:4.0|mcm:4.0|cumcm:4.0|regression:3.8|clustering:4.0|optimization:3.6|box-cox:4.5|lasso:4.2|spearman:4.2|correlation:3.5|statistical:3.6|forecast:3.5|pareto:4.2"),
        "safeQueries": ["mathematical modeling optimization workflow schematic", "statistical evaluation multi-panel comparison figure"],
    },
}

_STRONG_BIO_RE = re.compile(
    r"(?:spatial\s+transcriptom|single[- ]?cell|transcriptom|proteom|genom|cellspa|organoid|"
    r"histolog|patholog|alphafold|evoformer|pairformer|rfdiffusion|mouse\s*brain|neurotransmitter|"
    r"liquid\s+biopsy|nanoparticle|hydrogel|protein\s+corona|tumor|tumour|pmc13814799|"
    r"\b(?:gene|genes|protein|proteins|peptide|rna|dna|mrna|scrna|umap|cortex|neuron|neurons|cellular)\b|"
    r"空间转录组|空间组学|单细胞|转录组|蛋白冠|水凝胶|液态活检|小鼠脑|大脑皮层|神经元|神经递质|纳米粒|纳米球|病理|测序|基因|蛋白|肿瘤|细胞)",
    re.I,
)
_TECH_DOMAINS = {"cs_ai_hci", "hardware_robotics_optics"}
_COMPAT_DOMAIN_SCORE: Dict[Tuple[str, str], float] = {
    ("cs_ai_hci", "hardware_robotics_optics"): 6.5, ("hardware_robotics_optics", "cs_ai_hci"): 6.5,
    ("cs_ai_hci", "general_math_stats"): 4.8, ("general_math_stats", "cs_ai_hci"): 5.0,
    ("cs_ai_hci", "clinical_med_device"): 3.8, ("clinical_med_device", "cs_ai_hci"): 4.5,
    ("cs_ai_hci", "earth_env_social"): 2.5, ("earth_env_social", "cs_ai_hci"): 3.0,
    ("hardware_robotics_optics", "general_math_stats"): 5.2, ("general_math_stats", "hardware_robotics_optics"): 5.2,
    ("hardware_robotics_optics", "earth_env_social"): 4.8, ("earth_env_social", "hardware_robotics_optics"): 4.8,
    ("hardware_robotics_optics", "clinical_med_device"): 4.0, ("clinical_med_device", "hardware_robotics_optics"): 4.2,
    ("clinical_med_device", "bio_omics_molecular"): 5.5, ("bio_omics_molecular", "clinical_med_device"): 5.5,
    ("clinical_med_device", "general_math_stats"): 4.8, ("general_math_stats", "clinical_med_device"): 4.8,
    ("earth_env_social", "general_math_stats"): 5.8, ("general_math_stats", "earth_env_social"): 5.8,
    ("bio_omics_molecular", "general_math_stats"): 3.5, ("general_math_stats", "bio_omics_molecular"): 3.0,
}


def _score_bucket(low: str, table: Dict[str, Dict[str, Any]]) -> Dict[str, float]:
    scores: Dict[str, float] = {}
    for key, spec in table.items():
        total = 0.0
        for kw, weight in spec["keywords"]:
            hit = bool(re.search(rf"\b{re.escape(kw)}\b", low)) if (kw.isascii() and len(kw) <= 4) else (kw in low)
            if hit:
                total += weight
        scores[key] = round(total, 2)
    return scores


def has_strong_bio_omics_signal(text: str) -> bool:
    """Return True when candidate text clearly belongs to wet-lab / molecular / spatial omics biology."""
    return bool(_STRONG_BIO_RE.search(str(text or "")))


def classify_topology_and_domain(text: str) -> Dict[str, Any]:
    """Infer canonical (topology, domainFamily) + confidence + domain-safe structural anchors."""
    low = str(text or "").lower()
    topo_scores = _score_bucket(low, CANONICAL_TOPOLOGIES)
    dom_scores = _score_bucket(low, DOMAIN_FAMILIES)
    bio_hits = len(_STRONG_BIO_RE.findall(low))
    if bio_hits >= 2:
        dom_scores["bio_omics_molecular"] += bio_hits * 3.5
        topo_scores["bio_molecular_pathway"] += bio_hits * 2.0

    ranked_topo = sorted(topo_scores.items(), key=lambda kv: kv[1], reverse=True)
    ranked_dom = sorted(dom_scores.items(), key=lambda kv: kv[1], reverse=True)
    best_topo, top_t = ranked_topo[0]
    best_dom, top_d = ranked_dom[0]
    if top_t <= 0.0:
        best_topo = "research_roadmap"
    if top_d <= 0.0:
        best_dom = "general_math_stats"

    second_t = ranked_topo[1][1] if len(ranked_topo) > 1 else 0.0
    sec_topos = [k for k, v in ranked_topo[1:3] if v >= max(3.0, top_t * 0.30)]
    conf = min(1.0, top_t / 14.0) * 0.55 + min(1.0, top_d / 14.0) * 0.45
    if top_t > 0 and top_t > second_t * 1.25:
        conf = min(0.98, conf + 0.08)
    anchors = list(CANONICAL_TOPOLOGIES[best_topo]["anchors"])
    if best_dom != "bio_omics_molecular":
        anchors = [a for a in anchors if not has_strong_bio_omics_signal(a)]

    return {
        "topology": best_topo,
        "topologyLabel": CANONICAL_TOPOLOGIES[best_topo]["label"],
        "domainFamily": best_dom,
        "domainLabel": DOMAIN_FAMILIES[best_dom]["label"],
        "confidence": round(max(0.25, min(0.98, conf)), 2),
        "structuralAnchors": anchors,
        "domainQueries": list(DOMAIN_FAMILIES[best_dom]["safeQueries"]),
        "secondaryTopologies": sec_topos,
    }


def score_topology_domain_match(query_meta: Dict[str, Any], cand_text: str, cand_profile: str = "") -> Dict[str, Any]:
    """Score (topologyScore 0..10, domainScore 0..10) with HARD -12.0 cross-domain mismatch penalty."""
    q_topo = str(query_meta.get("topology") or "research_roadmap")
    q_dom = str(query_meta.get("domainFamily") or "general_math_stats")
    q_sec = set(query_meta.get("secondaryTopologies") or [])
    cand_meta = classify_topology_and_domain(cand_text)
    c_topo, c_dom = cand_meta["topology"], cand_meta["domainFamily"]
    cand_is_bio = (c_dom == "bio_omics_molecular") or has_strong_bio_omics_signal(cand_text)
    if cand_is_bio and c_dom != "bio_omics_molecular":
        c_dom = "bio_omics_molecular"
        cand_meta["domainFamily"], cand_meta["domainLabel"] = c_dom, DOMAIN_FAMILIES[c_dom]["label"]

    adj_set = CANONICAL_TOPOLOGIES.get(q_topo, {}).get("adjacent") or set()
    if c_topo == q_topo:
        topo_score = 10.0
    elif c_topo in q_sec or q_topo in set(cand_meta.get("secondaryTopologies") or []):
        topo_score = 8.0
    elif c_topo in adj_set:
        topo_score = 6.5
    elif c_topo == "bio_molecular_pathway" and q_topo != "bio_molecular_pathway":
        topo_score = 0.5
    else:
        topo_score = 2.5

    hard_mismatch = (q_dom in _TECH_DOMAINS and cand_is_bio) or (q_dom == "bio_omics_molecular" and c_dom in _TECH_DOMAINS)
    penalty = 0.0
    if hard_mismatch:
        dom_score, penalty, domain_compatible = 0.0, -12.0, False
    elif c_dom == q_dom:
        dom_score, domain_compatible = 10.0, True
    elif (q_dom, c_dom) in _COMPAT_DOMAIN_SCORE:
        dom_score, domain_compatible = _COMPAT_DOMAIN_SCORE[(q_dom, c_dom)], True
    else:
        dom_score = 1.5
        penalty = -4.0 if (q_dom == "bio_omics_molecular" or cand_is_bio) else 0.0
        domain_compatible = penalty == 0.0

    prof_bonus = 0.0
    if domain_compatible and cand_profile:
        p_low = cand_profile.lower()
        if p_low == "nsfc" and q_topo in ("cyber_physical_system", "human_ai_dialogue", "research_roadmap"):
            prof_bonus = 0.8
        elif p_low in ("mcm", "cumcm") and q_dom in ("general_math_stats", "earth_env_social"):
            prof_bonus = 0.6

    if domain_compatible:
        fit_pct = int(round(max(18.0, min(99.0, topo_score * 6.8 + dom_score * 3.0))))
        score_delta = round(topo_score * 0.70 + dom_score * 0.55 + prof_bonus, 2)
    else:
        fit_pct = int(round(max(4.0, min(26.0, topo_score * 2.2))))
        score_delta = round(penalty + min(0.0, topo_score * 0.15 - 0.5), 2)

    return {
        "topology": c_topo, "topologyLabel": cand_meta["topologyLabel"],
        "domainFamily": c_dom, "domainLabel": cand_meta["domainLabel"],
        "topologyScore": round(topo_score, 2), "domainScore": round(dom_score, 2),
        "topologyFitPct": fit_pct, "domainCompatible": domain_compatible, "scoreDelta": score_delta,
    }


def augment_search_expansion(topic: str, expanded: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Attach (topology, domainFamily) intelligence to AI search expansion & inject domain-safe queries."""
    q_meta = classify_topology_and_domain(topic)
    out = dict(expanded)
    en_q = list(out.get("english_queries") or [])
    s_kw = list(out.get("structural_keywords") or [])
    c_q = list(out.get("commons_queries") or [])
    if q_meta["domainFamily"] != "bio_omics_molecular":
        s_kw = [k for k in s_kw if not has_strong_bio_omics_signal(k)]
        en_q = list(dict.fromkeys(q_meta["domainQueries"][:2] + en_q))[:4]
        s_kw = list(dict.fromkeys(s_kw + [w for a in q_meta["structuralAnchors"] for w in a.lower().split() if len(w) > 3]))[:12]
        c_q = list(dict.fromkeys(q_meta["domainQueries"][:2] + c_q))[:3]
    out["english_queries"], out["structural_keywords"], out["commons_queries"] = en_q, s_kw, c_q
    LOGGER.debug("Search query classified: topology=%s domain=%s conf=%.2f", q_meta["topology"], q_meta["domainFamily"], q_meta["confidence"])
    return out, q_meta


def apply_topology_rerank(query_meta: Dict[str, Any], candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Idempotently score & rerank search candidates by Logic Topology x Domain Family compatibility."""
    for cand in candidates:
        if "domainCompatible" not in cand:
            cand_text = " ".join(str(cand.get(k) or "") for k in ("title", "journal", "caption", "figureLabel", "pmcid"))
            td = score_topology_domain_match(query_meta, cand_text)
            cand.update({
                "topology": td["topology"], "topologyLabel": td["topologyLabel"],
                "domainFamily": td["domainFamily"], "domainLabel": td["domainLabel"],
                "topologyFitPct": td["topologyFitPct"], "domainCompatible": td["domainCompatible"],
            })
            delta = int(round(td["scoreDelta"]))
            cand["relevanceScore"] = int(cand.get("relevanceScore") or 0) + delta
            cand["score"] = int(cand.get("score") or 0) + delta
    candidates.sort(
        key=lambda x: (1 if x.get("domainCompatible", True) else 0, 1 if x.get("localPath") else 0,
                       int(x.get("relevanceScore") or 0), int(x.get("score") or 0)),
        reverse=True,
    )
    return candidates
