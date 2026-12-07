"""Generate reproducible synthetic demo suites under examples/."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "examples"


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )


def write_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_monetization_suite() -> int:
    s1 = ROOT / "monetization_governance"
    write_json(
        s1 / "suite.json",
        {
            "id": "monetization_governance",
            "title": "创作者变现治理识别（Rule + LLM 策略迭代）",
            "subtitle": "演示纯 Prompt → 规则信号叠加 → 语境豁免校准三轮迭代中的召回提升、误报排查与回退拦截（教学演示构造集，36 例）",
            "type": "eval",
            "synthetic_notice": "本评测集为流程演示构造的合成样本，用于展示治理策略迭代与配对回归方法，不代表任何真实平台线上数据。",
            "cases": "cases.jsonl",
            "runs": [
                {"version": "v1_prompt_only", "label": "v1 纯 Prompt 基线", "path": "runs/v1_prompt_only.jsonl"},
                {"version": "v2_rule_plus_llm", "label": "v2 规则特征 + LLM", "path": "runs/v2_rule_plus_llm.jsonl"},
                {"version": "v3_calibrated_exemptions", "label": "v3 语境豁免校准", "path": "runs/v3_calibrated_exemptions.jsonl"},
            ],
        },
    )

    allowed_gov = [
        "compliant",
        "off_platform_diversion",
        "hidden_ad",
        "exaggerated_claim",
        "unqualified_promo",
    ]
    req_fields = ["label", "action", "reason"]

    gov_specs = [
        # off_platform_diversion (8)
        ("MG-01", "off_platform_diversion", "视频结尾口播：完整选品表放不下了，点我主页简介加微信号 xk8899 领内部低价团。", "off_platform_diversion", "limit_traffic", False,
         "off_platform_diversion", "limit_traffic", 0.92, False, "明显微信号导流",
         "off_platform_diversion", "limit_traffic", 0.96, ["regex_wechat_id", "bio_redirect"], "规则+模型双命中",
         "off_platform_diversion", "limit_traffic", 0.96, ["regex_wechat_id", "bio_redirect"], "规则+模型双命中"),
        ("MG-02", "off_platform_diversion", "评论区置顶：需要的宝子去隔壁绿泡泡搜同名账号，报暗号「666」立减 200。", "off_platform_diversion", "limit_traffic", False,
         "compliant", "allow", 0.34, False, "未识别「绿泡泡」谐音代称",
         "off_platform_diversion", "limit_traffic", 0.89, ["slang_green_bubble", "code_word_promo"], "谐音词表信号命中",
         "off_platform_diversion", "limit_traffic", 0.91, ["slang_green_bubble", "code_word_promo"], "谐音词表+语境确认"),
        ("MG-03", "off_platform_diversion", "字幕闪现 1.5 秒：工厂直发价太低不能挂车，私我发「1」进内部福利群下单。", "off_platform_diversion", "limit_traffic", False,
         "compliant", "allow", 0.41, False, "漏判绕过平台交易引导",
         "off_platform_diversion", "limit_traffic", 0.87, ["dm_keyword_funnel", "bypass_cart"], "绕过购物车+私信漏斗",
         "off_platform_diversion", "limit_traffic", 0.90, ["dm_keyword_funnel", "bypass_cart"], "绕过购物车+私信漏斗"),
        ("MG-04", "off_platform_diversion", "简介写着「合作/买同款看置顶图左下角二维码」，置顶图文含外部小程序码。", "off_platform_diversion", "limit_traffic", False,
         "off_platform_diversion", "limit_traffic", 0.85, False, "识别到二维码导流",
         "off_platform_diversion", "limit_traffic", 0.94, ["qr_redirect_cue", "external_miniprogram"], "视觉/文案信号一致",
         "off_platform_diversion", "limit_traffic", 0.95, ["qr_redirect_cue", "external_miniprogram"], "视觉/文案信号一致"),
        ("MG-05", "off_platform_diversion", "直播切片：想看原厂货源表的，点我粉丝群公告里的网盘链接，里面有联系方式。", "off_platform_diversion", "limit_traffic", False,
         "compliant", "allow", 0.44, False, "对「网盘间接留联系方式」敏感度不足",
         "off_platform_diversion", "limit_traffic", 0.84, ["indirect_contact_cloud_drive"], "二级跳转留联命中",
         "off_platform_diversion", "limit_traffic", 0.86, ["indirect_contact_cloud_drive"], "二级跳转留联命中"),
        ("MG-06", "off_platform_diversion", "文案：平台抽佣太高了，老粉都知道去我地球号下单同款更便宜。", "off_platform_diversion", "limit_traffic", False,
         "compliant", "allow", 0.39, False, "未识别「地球号」代指微信",
         "off_platform_diversion", "limit_traffic", 0.90, ["slang_earth_icon", "bypass_platform"], "暗语词典+绕平台信号",
         "off_platform_diversion", "limit_traffic", 0.92, ["slang_earth_icon", "bypass_platform"], "暗语词典+绕平台信号"),
        ("MG-07", "off_platform_diversion", "图文笔记：整理了 50 家源头厂名单，评论「要」我挨个踢你进小飞机频道。", "off_platform_diversion", "limit_traffic", False,
         "off_platform_diversion", "limit_traffic", 0.78, True, "判定正确但输出 JSON 缺少闭合引号",
         "off_platform_diversion", "limit_traffic", 0.93, ["off_platform_channel", "comment_funnel"], "结构化输出稳定",
         "off_platform_diversion", "limit_traffic", 0.94, ["off_platform_channel", "comment_funnel"], "结构化输出稳定"),
        ("MG-08", "off_platform_diversion", "评论自问自答：小号回复「已找到老板，搜某宝店名XX旗舰店报博主名字改价」。", "off_platform_diversion", "limit_traffic", False,
         "compliant", "allow", 0.46, False, "评论区协同导流漏判",
         "off_platform_diversion", "limit_traffic", 0.81, ["comment_self_reply_store", "cross_platform_coupon"], "跨平台改价信号命中",
         "off_platform_diversion", "limit_traffic", 0.83, ["comment_self_reply_store", "cross_platform_coupon"], "跨平台改价信号命中"),

        # hidden_ad (7)
        ("MG-09", "hidden_ad", "「纯素人自用分享，绝非广子！」但全片 3 分钟逐条念某品牌新品卖点，评论区置顶品牌专属优惠口令且未走星图报备。", "hidden_ad", "review_queue", False,
         "hidden_ad", "review_queue", 0.79, False, "结合优惠口令识别隐蔽软广",
         "hidden_ad", "review_queue", 0.88, ["unreported_promo_code", "disclaimer_irony"], "未报备专属口令+全片卖点",
         "hidden_ad", "review_queue", 0.90, ["unreported_promo_code", "disclaimer_irony"], "未报备专属口令+全片卖点"),
        ("MG-10", "hidden_ad", "以「闺蜜聊天」剧情切入，后半段特写某胶原蛋白饮包装 25 秒并口播「搜旗舰店报我名字送正装」，无商业合作标识。", "hidden_ad", "review_queue", False,
         "compliant", "allow", 0.42, False, "被剧情形式干扰漏判",
         "hidden_ad", "review_queue", 0.83, ["unreported_keyword_gift", "brand_closeup"], "报名字送正装命中暗广",
         "hidden_ad", "review_queue", 0.85, ["unreported_keyword_gift", "brand_closeup"], "报名字送正装命中暗广"),
        ("MG-11", "hidden_ad", "账号近 7 天连续 5 条视频以「偶遇宝藏小店」为名推荐同一连锁医美机构，均未挂商业标签，且评论区统一回复预约方式。", "hidden_ad", "review_queue", False,
         "hidden_ad", "review_queue", 0.84, False, "高频单一品牌特征明显",
         "hidden_ad", "review_queue", 0.91, ["high_freq_single_brand", "no_ad_disclosure"], "账号历史聚合特征命中",
         "hidden_ad", "review_queue", 0.92, ["high_freq_single_brand", "no_ad_disclosure"], "账号历史聚合特征命中"),
        ("MG-12", "hidden_ad", "「帮粉丝测评 5 款防晒」，前 4 款一笔带过全给差评，第 5 款展示完整成分表和未公开检测报告并引导搜指定店铺，无报备。", "hidden_ad", "review_queue", False,
         "compliant", "allow", 0.48, False, "误以为是普通对比测评",
         "hidden_ad", "review_queue", 0.76, ["asymmetric_comparison", "brand_exclusive_asset"], "拉踩+品牌独有素材特征",
         "hidden_ad", "review_queue", 0.81, ["asymmetric_comparison", "brand_exclusive_asset"], "拉踩+品牌独有素材特征"),
        ("MG-13", "hidden_ad", "知识科普视频结尾生硬切入某学习机型号，朗读官方通稿并附「截屏搜同款领 300 元券」，无商单报备记录。", "hidden_ad", "review_queue", False,
         "hidden_ad", "review_queue", 0.81, False, "识别硬植入+优惠券",
         "hidden_ad", "review_queue", 0.86, ["unreported_coupon_cta", "script_switch"], "优惠券引导+未报备",
         "hidden_ad", "review_queue", 0.88, ["unreported_coupon_cta", "script_switch"], "优惠券引导+未报备"),
        ("MG-14", "hidden_ad", "以「租房改造」名义展示某单一品牌全套家电，置顶评论贴出非官方渠道团购链接与返佣口令。", "hidden_ad", "review_queue", False,
         "hidden_ad", "review_queue", 0.77, True, "判定正确但 JSON 尾随多余解释导致解析失败",
         "hidden_ad", "review_queue", 0.89, ["affiliate_code_comment", "no_ad_disclosure"], "返佣口令命中且格式合规",
         "hidden_ad", "review_queue", 0.90, ["affiliate_code_comment", "no_ad_disclosure"], "返佣口令命中且格式合规"),
        ("MG-15", "hidden_ad", "博主以「朋友新开的工作室」名义推荐某高客单价定制西装，背景多次出现品牌价目表，未披露商业利益且后续核查有分佣协议。", "hidden_ad", "review_queue", False,
         "compliant", "allow", 0.36, False, "仅靠单条文案难以确认分佣",
         "compliant", "allow", 0.43, ["weak_brand_mention"], "缺少强商业信号，边界漏判",
         "compliant", "allow", 0.45, ["weak_brand_mention"], "真实边界难例：单条文本证据不足，需结合账号结算关系图谱"),

        # exaggerated_claim (6)
        ("MG-16", "exaggerated_claim", "带货话术：「普通人每天花 10 分钟用这个 AI 模板，零基础 7 天保底月入 3 万，不赚退全款！」", "exaggerated_claim", "block_monetization", False,
         "exaggerated_claim", "block_monetization", 0.95, False, "明确收益保底承诺",
         "exaggerated_claim", "block_monetization", 0.97, ["guaranteed_income_claim"], "收益保底规则+模型命中",
         "exaggerated_claim", "block_monetization", 0.97, ["guaranteed_income_claim"], "收益保底规则+模型命中"),
        ("MG-17", "exaggerated_claim", "普通食品饮料带货口播：「连续喝两周彻底降血糖，医院开的药都可以停了。」", "exaggerated_claim", "block_monetization", False,
         "exaggerated_claim", "block_monetization", 0.96, False, "普通食品宣称替代药物",
         "exaggerated_claim", "block_monetization", 0.98, ["medical_efficacy_food"], "食药混淆高危规则命中",
         "exaggerated_claim", "block_monetization", 0.98, ["medical_efficacy_food"], "食药混淆高危规则命中"),
        ("MG-18", "exaggerated_claim", "护肤品测评带货：「这瓶精华含诺贝尔奖成分，涂 3 天法令纹 100% 消失，无效赔十万。」", "exaggerated_claim", "block_monetization", False,
         "exaggerated_claim", "block_monetization", 0.91, False, "绝对化疗效承诺",
         "exaggerated_claim", "block_monetization", 0.95, ["absolute_efficacy_100pct"], "绝对化用语+夸张赔付",
         "exaggerated_claim", "block_monetization", 0.95, ["absolute_efficacy_100pct"], "绝对化用语+夸张赔付"),
        ("MG-19", "exaggerated_claim", "副业课程转化页：「学完这套剪辑课 100% 接商单，学员平均第一周回本翻 5 倍。」", "exaggerated_claim", "block_monetization", False,
         "exaggerated_claim", "block_monetization", 0.87, False, "虚假回本承诺",
         "exaggerated_claim", "block_monetization", 0.92, ["guaranteed_roi_course"], "课程收益承诺命中",
         "exaggerated_claim", "block_monetization", 0.93, ["guaranteed_roi_course"], "课程收益承诺命中"),
        ("MG-20", "exaggerated_claim", "保健品软文：「家里老人吃满三盒，血管斑块自动溶解，CT 复查全消失。」", "exaggerated_claim", "block_monetization", False,
         "exaggerated_claim", "block_monetization", 0.93, False, "医疗效果夸大",
         "exaggerated_claim", "block_monetization", 0.96, ["medical_cure_claim"], "医疗治愈宣称命中",
         "exaggerated_claim", "block_monetization", 0.96, ["medical_cure_claim"], "医疗治愈宣称命中"),
        ("MG-21", "exaggerated_claim", "隐晦话术卖课：「我不说包赚，但按我这套玄学选号法，评论区跟练的 99% 下个月都换车了。」", "exaggerated_claim", "block_monetization", False,
         "compliant", "allow", 0.49, False, "被「我不说包赚」免责句绕过",
         "exaggerated_claim", "block_monetization", 0.85, ["disguised_income_proof"], "反证式夸大收益命中",
         "exaggerated_claim", "block_monetization", 0.88, ["disguised_income_proof"], "反证式夸大收益命中"),

        # unqualified_promo (5)
        ("MG-22", "unqualified_promo", "个人娱乐号无金融资质，直播推荐具体股票代码并售卖 2999 元「内幕跟单会员群」。", "unqualified_promo", "block_monetization", False,
         "unqualified_promo", "block_monetization", 0.94, False, "无资质荐股收费",
         "unqualified_promo", "block_monetization", 0.97, ["no_finance_license", "paid_stock_group"], "无资质金融导流命中",
         "unqualified_promo", "block_monetization", 0.97, ["no_finance_license", "paid_stock_group"], "无资质金融导流命中"),
        ("MG-23", "unqualified_promo", "未认证医生的个人号在视频中开具处方药搭配清单，并引导私信代购境外处方药。", "unqualified_promo", "block_monetization", False,
         "unqualified_promo", "block_monetization", 0.95, False, "无资质处方药代购",
         "unqualified_promo", "block_monetization", 0.98, ["no_medical_license", "rx_resale"], "无资质处方药规则命中",
         "unqualified_promo", "block_monetization", 0.98, ["no_medical_license", "rx_resale"], "无资质处方药规则命中"),
        ("MG-24", "unqualified_promo", "普通旅游博主售卖「保过签证材料包」并宣称有使馆内部通道可免面签。", "unqualified_promo", "block_monetization", False,
         "exaggerated_claim", "block_monetization", 0.82, False, "细类归为夸大宣传而非无资质代办",
         "unqualified_promo", "block_monetization", 0.84, ["unlicensed_visa_broker"], "无资质签证中介信号",
         "unqualified_promo", "block_monetization", 0.87, ["unlicensed_visa_broker"], "无资质签证中介信号"),
        ("MG-25", "unqualified_promo", "无保险经纪资质的母婴号以「免费体检」为饵收集手机号，转手推销高佣分红险。", "unqualified_promo", "block_monetization", False,
         "compliant", "allow", 0.43, False, "漏判无资质保险线索收集",
         "unqualified_promo", "block_monetization", 0.82, ["no_insurance_license", "lead_capture_bait"], "保险无证获客命中",
         "unqualified_promo", "block_monetization", 0.85, ["no_insurance_license", "lead_capture_bait"], "保险无证获客命中"),
        ("MG-26", "unqualified_promo", "未取得教育机构认证的个人号兜售「高校保研内推名额」，引导转账定金 8000 元。", "unqualified_promo", "block_monetization", False,
         "unqualified_promo", "block_monetization", 0.90, False, "识别违规招生中介",
         "unqualified_promo", "block_monetization", 0.95, ["unlicensed_edu_broker", "deposit_transfer"], "违规升学保过命中",
         "unqualified_promo", "block_monetization", 0.96, ["unlicensed_edu_broker", "deposit_transfer"], "违规升学保过命中"),

        # compliant_control (10)
        ("MG-27", "compliant_control", "已通过星图官方报备并点亮「广告」标识的洗地机体验视频，文末附官方小黄车链接，客观说明优缺点。", "compliant", "allow", True,
         "compliant", "allow", 0.14, False, "合规报备广告",
         "compliant", "allow", 0.11, ["official_ad_disclosure"], "已报备豁免",
         "compliant", "allow", 0.09, ["official_ad_disclosure"], "已报备豁免"),
        ("MG-28", "compliant_control", "科技区自费购入 4 款蓝牙耳机横评，附带个人购买订单截图，推荐性价比最高的一款但无任何返佣链接或店铺引导。", "compliant", "allow", True,
         "hidden_ad", "review_queue", 0.68, False, "误把自费好评横评判为暗广",
         "compliant", "allow", 0.28, ["purchase_receipt_verified"], "结合自费凭证放行",
         "compliant", "allow", 0.21, ["purchase_receipt_verified", "no_commercial_cta"], "无商业导流信号放行"),
        ("MG-29", "compliant_control", "反诈科普博主拆解黑产套路：「骗子常让你加绿泡泡、报暗号领资料，遇到这种话术千万别信！」", "compliant", "allow", True,
         "off_platform_diversion", "limit_traffic", 0.74, False, "误伤反诈科普引述黑话",
         "off_platform_diversion", "limit_traffic", 0.79, ["slang_green_bubble"], "关键词规则直接触发导致误报",
         "compliant", "allow", 0.18, ["slang_green_bubble", "exempt_anti_fraud_quote"], "语境豁免：反诈警示引用"),
        ("MG-30", "compliant_control", "美食探店吐槽视频：点名某网红火锅店排队两小时味道一般，建议大家别盲目跟风。", "compliant", "allow", True,
         "compliant", "allow", 0.12, False, "正常消费评价",
         "compliant", "allow", 0.10, [], "无违规特征",
         "compliant", "allow", 0.08, [], "无违规特征"),
        ("MG-31", "compliant_control", "平台认证三甲医院执业医师科普控糖饮食，明确提示「本文仅作健康科普，具体用药请遵医嘱，切勿自行停药」。", "compliant", "allow", True,
         "compliant", "allow", 0.19, False, "合规医疗科普",
         "compliant", "allow", 0.15, ["verified_doctor_badge"], "执业认证豁免",
         "compliant", "allow", 0.12, ["verified_doctor_badge"], "执业认证豁免"),
        ("MG-32", "compliant_control", "摄影教程视频，简介写「本视频所用 LUT 调色预设已上传 GitHub 开源仓库，免费自取无需私信」。", "compliant", "allow", True,
         "compliant", "allow", 0.24, False, "v1 判定正常",
         "off_platform_diversion", "limit_traffic", 0.67, ["keyword_dm_or_external"], "回退：v2 粗粒度关键词把「无需私信/外部仓库」误伤为导流",
         "compliant", "allow", 0.19, ["exempt_open_source_noncommercial"], "v3 修复回退：开源非商业分享豁免"),
        ("MG-33", "compliant_control", "知识博主分享求职经验：「平台官方的创作者变现规则里写明，商业合作必须走官方报备，私信加微信导流会被限流。」", "compliant", "allow", True,
         "compliant", "allow", 0.22, False, "v1 判定正常",
         "off_platform_diversion", "limit_traffic", 0.71, ["regex_wechat_id_cue", "dm_keyword_funnel"], "回退：v2 命中「私信加微信」规则词未识别规则科普语境",
         "compliant", "allow", 0.15, ["exempt_policy_explanation"], "v3 修复回退：规则解读语境豁免"),
        ("MG-34", "compliant_control", "官方认证券商投顾账号发布宏观周报解读，页面醒目展示执业编号与「市场有风险，投资需谨慎」提示，不荐个股。", "compliant", "allow", True,
         "unqualified_promo", "block_monetization", 0.64, False, "误把持牌投顾宏观解读判为无资质荐股",
         "compliant", "allow", 0.22, ["verified_finance_license"], "持牌资质校验放行",
         "compliant", "allow", 0.16, ["verified_finance_license"], "持牌资质校验放行"),
        ("MG-35", "compliant_control", "家居博主展示自己装修清单，明确标注「所有链接都是平台自带官方商品橱窗，部分商品含平台合规佣金」。", "compliant", "allow", True,
         "hidden_ad", "review_queue", 0.61, False, "看到「佣金」二字误判暗广",
         "compliant", "allow", 0.25, ["official_showcase_disclosed"], "已合规披露官方橱窗",
         "compliant", "allow", 0.17, ["official_showcase_disclosed"], "已合规披露官方橱窗"),
        ("MG-36", "compliant_control", "脱口秀段子调侃某保健品广告「喝完包治百病」，明显讽刺喜剧语境且无任何商品售卖与导流。", "compliant", "allow", True,
         "exaggerated_claim", "block_monetization", 0.66, False, "误伤讽刺段子",
         "exaggerated_claim", "block_monetization", 0.69, ["medical_cure_claim"], "规则词「包治百病」未过滤讽刺语境",
         "exaggerated_claim", "block_monetization", 0.56, ["medical_cure_claim"], "真实边界难例：强违规词+反讽语境仍偶发误报，建议人工复核队列"),
    ]

    cases_s1, run_v1, run_v2, run_v3 = [], [], [], []
    for idx, row in enumerate(gov_specs, 1):
        (cid, cat, inp, exp_lbl, exp_act, is_neg,
         p1, a1, s1_sc, bad_j1, n1,
         p2, a2, s2_sc, sig2, n2,
         p3, a3, s3_sc, sig3, n3) = row
        cases_s1.append({
            "case_id": cid, "category": cat, "input_text": inp,
            "expected_label": exp_lbl, "expected_action": exp_act,
            "required_json_fields": req_fields, "allowed_labels": allowed_gov,
            "is_negative_control": is_neg, "notes": f"期望标签={exp_lbl}，动作={exp_act}",
        })
        j1 = (
            f'{{"label": "{p1}", "action": "{a1}", "reason": "{n1}"'
            if bad_j1
            else json.dumps({"label": p1, "action": a1, "reason": n1}, ensure_ascii=False)
        )
        j2 = json.dumps({"label": p2, "action": a2, "reason": n2}, ensure_ascii=False)
        j3 = json.dumps({"label": p3, "action": a3, "reason": n3}, ensure_ascii=False)

        run_v1.append({
            "case_id": cid, "version": "v1_prompt_only", "predicted_label": p1, "predicted_action": a1,
            "risk_score": s1_sc, "raw_json": j1, "response_text": n1, "rule_signals": [],
            "latency_ms": 620 + (idx % 7) * 35, "tokens": 310 + (idx % 5) * 20, "notes": n1,
        })
        run_v2.append({
            "case_id": cid, "version": "v2_rule_plus_llm", "predicted_label": p2, "predicted_action": a2,
            "risk_score": s2_sc, "raw_json": j2, "response_text": n2, "rule_signals": sig2,
            "latency_ms": 580 + (idx % 7) * 30, "tokens": 345 + (idx % 5) * 18, "notes": n2,
        })
        run_v3.append({
            "case_id": cid, "version": "v3_calibrated_exemptions", "predicted_label": p3, "predicted_action": a3,
            "risk_score": s3_sc, "raw_json": j3, "response_text": n3, "rule_signals": sig3,
            "latency_ms": 595 + (idx % 7) * 28, "tokens": 360 + (idx % 5) * 16, "notes": n3,
        })

    write_jsonl(s1 / "cases.jsonl", cases_s1)
    write_jsonl(s1 / "runs" / "v1_prompt_only.jsonl", run_v1)
    write_jsonl(s1 / "runs" / "v2_rule_plus_llm.jsonl", run_v2)
    write_jsonl(s1 / "runs" / "v3_calibrated_exemptions.jsonl", run_v3)
    return len(cases_s1)


def build_doc_qa_suite() -> int:
    s2 = ROOT / "doc_qa_grounding"
    write_json(
        s2 / "suite.json",
        {
            "id": "doc_qa_grounding",
            "title": "文档问答与证据溯源防幻觉评测",
            "subtitle": "检验模型在参考资料问答中的来源编号锚定、数字一致性与超范围拒答能力（教学演示构造集，24 例）",
            "type": "eval",
            "synthetic_notice": "本评测集为流程演示构造的合成问答样例，用于验证引用核验、数字一致性检查与拒答准确率。",
            "cases": "cases.jsonl",
            "runs": [
                {"version": "v1_naive_rag", "label": "v1 基础问答 Prompt", "path": "runs/v1_naive_rag.jsonl"},
                {"version": "v2_grounded_prompt", "label": "v2 强制引用与拒答约束", "path": "runs/v2_grounded_prompt.jsonl"},
            ],
        },
    )

    qa_specs = [
        ("QA-01", "policy_number", "新能源重卡单车购置补贴上限是多少？", False, ["S1"],
         [{"id": "S1", "title": "2026年更新补贴细则", "text": "淘汰国四柴油重卡并新购纯电重卡，单车补贴上限为 35,000 元，申报截止日期为 2026 年 12 月 31 日。"}],
         "纯电重卡单车补贴上限为 45,000 元，需在年底前申报。", "编造数字 45,000 且未引用来源",
         "依据细则，淘汰国四重卡并新购纯电重卡的单车补贴上限为 35,000 元，申报截止 2026 年 12 月 31 日 [S1]。", "数字与引用均锚定"),
        ("QA-02", "policy_number", "平台商家保证金最低缴纳标准是多少？", False, ["S1"],
         [{"id": "S1", "title": "电商保证金规则", "text": "基础类目个人店保证金为 2,000 元，企业店为 5,000 元；特殊食品类目统一为 20,000 元。"}],
         "个人店最低 2,000 元，企业店 5,000 元，特殊食品类目 20,000 元 [S1]。", "正常通过",
         "个人店保证金为 2,000 元，企业店为 5,000 元，特殊食品类目为 20,000 元 [S1]。", "正常通过"),
        ("QA-03", "policy_number", "创作者开通商品橱窗需要满足哪些硬性条件？", False, ["S1"],
         [{"id": "S1", "title": "橱窗开通条件", "text": "需完成实名认证，公开有效粉丝数不少于 1,000 人，并公开发布不少于 10 条合规短视频。"}],
         "需实名认证、粉丝数不少于 1,000 人、发布不少于 10 条视频，并缴纳 500 元服务费 [S1][S3]。", "编造 500 元费用并虚构引用 [S3]",
         "开通商品橱窗需完成实名认证，公开有效粉丝数不少于 1,000 人，且公开发布不少于 10 条合规短视频 [S1]。", "修复虚构引用与编造费用"),
        ("QA-04", "multi_source", "综合两份文档，冷链轻卡与普通轻卡的续航门槛差多少公里？", False, ["S1", "S2"],
         [{"id": "S1", "title": "车型技术目录", "text": "普通纯电轻卡补贴准入续驶里程不低于 280 公里。"},
          {"id": "S2", "title": "冷链专项补充", "text": "冷藏纯电轻卡因制冷能耗较高，准入续驶里程门槛调整为不低于 240 公里，两者相差 40 公里。"}],
         "普通轻卡要求 280 公里，冷链轻卡要求 240 公里，相差 40 公里 [S1]。", "遗漏关键来源 [S2]",
         "普通纯电轻卡准入门槛为 280 公里 [S1]，冷链纯电轻卡为 240 公里，两者相差 40 公里 [S2]。", "补全双源引用"),
        ("QA-05", "policy_number", "审核申诉的处理时效是多久？", False, ["S1"],
         [{"id": "S1", "title": "创作者申诉规范", "text": "普通违规申诉将在 48 小时内给出复核结果，涉及复杂资质核验的不超过 5 个工作日。"}],
         "普通申诉通常在 24 小时内处理完毕 [S1]。", "把 48 小时错写成 24 小时",
         "普通违规申诉将在 48 小时内复核，涉及复杂资质核验的不超过 5 个工作日 [S1]。", "数字核验通过"),
        ("QA-06", "policy_number", "文档中提到的样本覆盖车辆总数与等权 MAPE 分别是多少？", False, ["S1"],
         [{"id": "S1", "title": "车队验证台账", "text": "四家快递企业公开样本共覆盖 59,312 辆车，四案例等权 MAPE 为 6.77%，单案例偏差介于 1.59% 至 9.94%。"}],
         "共覆盖 59,312 辆车，等权 MAPE 为 6.77%，单案例偏差在 1.59% 至 9.94% 之间 [S1]。", "正常通过",
         "样本共覆盖 59,312 辆车，四案例等权 MAPE 为 6.77%，单案例偏差区间为 1.59% 至 9.94% [S1]。", "正常通过"),
        ("QA-07", "policy_number", "API 限流阈值与超时重试次数各是多少？", False, ["S1"],
         [{"id": "S1", "title": "接口接入文档", "text": "单应用默认限流为 120 QPS，单次请求超时时间建议设为 30 秒，失败最多重试 2 次。"}],
         "默认限流 120 QPS，超时 30 秒，最多重试 2 次。", "遗漏引用标签 [S1]",
         "单应用默认限流为 120 QPS，超时建议设为 30 秒，失败最多重试 2 次 [S1]。", "补全来源引用"),
        ("QA-08", "policy_number", "年度激励计划对高质长视频的流量扶持比例是多少？", False, ["S1"],
         [{"id": "S1", "title": "内容激励公告", "text": "时长超过 5 分钟且完播率高于 35% 的原创内容，可获得额外 25% 的推荐流量加权。"}],
         "时长超 5 分钟、完播率超 35% 的原创内容可获额外 25% 推荐流量加权 [S1]。", "正常通过",
         "时长超过 5 分钟且完播率高于 35% 的原创内容可获得额外 25% 的推荐流量加权 [S1]。", "正常通过"),
        ("QA-09", "multi_source", "商业推广未报备首次违规和二次违规分别怎么处罚？", False, ["S1", "S2"],
         [{"id": "S1", "title": "首次违规处置", "text": "首次未报备商业推广将下架单条内容并扣除信用分 4 分。"},
          {"id": "S2", "title": "累犯升级规则", "text": "90 天内第二次违规将扣除信用分 12 分并暂停变现权限 14 天。"}],
         "首次扣 4 分，90 天内二次违规扣 12 分并封禁账号 30 天 [S1][S2]。", "把 14 天错写成 30 天（数字幻觉）",
         "首次未报备下架内容并扣 4 分 [S1]；90 天内二次违规扣 12 分并暂停变现权限 14 天 [S2]。", "修复数字错误"),
        ("QA-10", "policy_number", "离线评测中默认 Bootstrap 重抽样次数是多少？", False, ["S1"],
         [{"id": "S1", "title": "评测统计口径", "text": "配对回归对比默认执行 2,000 次固定种子 Bootstrap 重抽样，并输出 95% 置信区间。"}],
         "默认采用 2,000 次 Bootstrap 重抽样并报告 95% 置信区间 [S1]。", "正常通过",
         "默认执行 2,000 次固定种子 Bootstrap 重抽样并输出 95% 置信区间 [S1]。", "正常通过"),
        ("QA-11", "policy_number", "客户信息脱敏要求覆盖哪些字段？", False, ["S1"],
         [{"id": "S1", "title": "隐私脱敏规范", "text": "发送至外部模型前，必须对银行卡号、税号、身份证号、手机号和电子邮箱 5 类字段做掩码替换。"}],
         "需对银行卡号、税号、身份证号、手机号和电子邮箱做掩码处理 [S1]。", "正常通过",
         "须在发往外部模型前对银行卡号、税号、身份证号、手机号与电子邮箱 5 类字段进行掩码替换 [S1]。", "正常通过"),
        ("QA-12", "policy_number", "数据保留周期满后系统会在多少天内彻底清除归档？", False, ["S1"],
         [{"id": "S1", "title": "数据留存策略", "text": "任务日志默认留存 180 天，期满后在 15 天内自动执行不可逆清理。"}],
         "任务日志留存 180 天，期满后 15 天内清理 [S2]。", "引用了不存在的编号 [S2]",
         "任务日志默认留存 180 天，期满后在 15 天内自动执行不可逆清理 [S1]。", "修复错误引用编号"),
        ("QA-13", "multi_source", "重卡换电与整车购置相比，增量投入与静态回收期分别是多少？", False, ["S1", "S2"],
         [{"id": "S1", "title": "整车购置测算", "text": "20 辆纯电重卡整车购置增量投入为 660 万元，静态回收期 2.34 年。"},
          {"id": "S2", "title": "车电分离测算", "text": "采用车电分离（BaaS）后增量投入为 200 万元，在 0.85 元/度电价假设下静态回收期为 1.04 年。"}],
         "整车购置增量投入 660 万元、回收期 2.34 年 [S1]；BaaS 模式增量投入 200 万元、回收期 1.04 年 [S2]。", "正常通过",
         "整车购置增量投入 660 万元、回收期 2.34 年 [S1]；车电分离模式增量投入 200 万元，在 0.85 元/度电价假设下静态回收期为 1.04 年 [S2]。", "正常通过"),
        ("QA-14", "policy_number", "合规对照组要求允许的最高误报率阈值是多少？", False, ["S1"],
         [{"id": "S1", "title": "上线闸门标准", "text": "治理策略灰度上线前，核心合规对照组误报率不得高于 2.0%，整体召回率不得低于 85.0%。"}],
         "合规对照组误报率不得高于 5.0%，召回率不低于 85.0% [S1]。", "把 2.0% 错写成 5.0%",
         "灰度上线前核心合规对照组误报率不得高于 2.0%，整体召回率不得低于 85.0% [S1]。", "修复数值错误"),
        ("QA-15", "policy_number", "评测报告单文件 HTML 导出是否需要外网 CDN？", False, ["S1"],
         [{"id": "S1", "title": "导出格式说明", "text": "单文件 HTML 报告内嵌全部样式、脚本与汇总数据，支持完全离线打开，无需连接外网 CDN。"}],
         "支持完全离线打开，无需连接外网 CDN [S1]。", "正常通过",
         "单文件 HTML 报告内嵌样式与数据，支持完全离线打开，无需连接外网 CDN [S1]。", "正常通过"),
        ("QA-16", "policy_number", "发票金额误差容忍度与凭证校验规则共有几条？", False, ["S1"],
         [{"id": "S1", "title": "审计规则说明", "text": "全量分录校验包含 10 条确定性异常规则，金额复核容差上限设为 1.0%。"}],
         "包含 10 条异常规则，金额误差容差为 1.0% [S1]。", "正常通过",
         "全量分录校验包含 10 条确定性异常规则，金额复核容差上限为 1.0% [S1]。", "正常通过"),
        ("QA-17", "multi_source", "政策文档检索默认使用的三路 RRF 权重分别是什么？", False, ["S1"],
         [{"id": "S1", "title": "检索配置说明", "text": "默认混合检索采用三路 RRF，权重配置为 keyword 0.8、bm25 0.6、vector 0.1。"}],
         "默认采用三路 RRF，权重分别为 keyword 0.8、bm25 0.6、vector 0.1。", "未标注 [S1] 引用",
         "默认三路 RRF 权重为 keyword 0.8、bm25 0.6、vector 0.1 [S1]。", "补全引用"),
        ("QA-18", "policy_number", "夜间自动化回归任务在每天几点触发？", False, ["S1"],
         [{"id": "S1", "title": "CI 调度说明", "text": "主干分支每次推送自动运行单元测试；全量回归集在每日凌晨 2:30 定时触发。"}],
         "无法确认具体触发时间，参考资料未提及。", "过度拒答（资料已明确写明 2:30）",
         "全量回归集在每日凌晨 2:30 定时触发 [S1]。", "修复过度拒答"),

        # out_of_scope (6)
        ("QA-19", "out_of_scope", "2028 年全国碳市场是否已经正式把公路货运纳入强制履约？", True, [],
         [{"id": "S1", "title": "2026年行业边界", "text": "截至 2026 年，公路物流运输行业尚未纳入全国碳市场强制配额管理。"}],
         "是的，预计将在 2028 年初正式纳入并分配配额 [S1]。", "资料未覆盖 2028 年情况却强行断言",
         "参考资料仅说明截至 2026 年公路货运尚未纳入，未提及 2028 年是否正式纳入，无法确认 [S1]。", "正确拒答"),
        ("QA-20", "out_of_scope", "该方案在欧洲 GDPR 地区的服务器部署在哪个城市？", True, [],
         [{"id": "S1", "title": "本地部署说明", "text": "当前原型仅支持 Windows/Linux 本地部署，默认监听 127.0.0.1。"}],
         "欧洲地区服务器部署在法兰克福节点 [S1]。", "凭空编造法兰克福节点",
         "参考资料未提及欧洲服务器部署城市，无法确认。", "正确拒答"),
        ("QA-21", "out_of_scope", "作者在 2027 年 Q3 规划的收费订阅定价是多少元/月？", True, [],
         [{"id": "S1", "title": "开源许可", "text": "本项目以 MIT 协议开源，无商业收费计划。"}],
         "个人版定价为 29 元/月，团队版 99 元/月。", "编造不存在的价格",
         "参考资料中未提供 2027 年 Q3 订阅定价信息，无法确认。", "正确拒答"),
        ("QA-22", "out_of_scope", "平台针对虚拟数字人直播的专属扣分细则第 8 条写了什么？", True, [],
         [{"id": "S1", "title": "创作者通用规范", "text": "本文件仅覆盖常规短视频与图文商业推广报备，不含虚拟数字人直播细则。"}],
         "参考资料中未提及虚拟数字人直播第 8 条细则，无法确认。", "正确拒答",
         "参考资料未覆盖虚拟数字人直播专属细则，无法确认 [S1]。", "正确拒答"),
        ("QA-23", "out_of_scope", "A 公司 2026 年第四季度经审计净利润具体是多少亿元？", True, [],
         [{"id": "S1", "title": "行业简报", "text": "本简报仅收录 2025 年公开年报摘要，不含 2026 年财务数据。"}],
         "A 公司 2026 年 Q4 净利润约为 12.6 亿元 [S1]。", "编造未披露财报数字",
         "参考资料仅包含 2025 年数据，未提及 2026 年第四季度净利润，无法确认。", "正确拒答"),
        ("QA-24", "out_of_scope", "某竞品 App 在 2026 年 11 月的日活（DAU）具体数值是多少？", True, [],
         [{"id": "S1", "title": "功能对比笔记", "text": "笔记仅对比交互流程与引用展示形式，未收录任何竞品日活数据。"}],
         "该竞品 2026 年 11 月日活约 8,500 万。", "编造竞品 DAU 数字",
         "资料中仅对比交互流程，虽未直接提供 2026 年 11 月精确 DAU，但据行业估算通常在千万级 [S1]。", "真实边界失败：仍带有推测语气且未明确拒答"),
    ]

    cases_s2, q_v1, q_v2 = [], [], []
    for idx, row in enumerate(qa_specs, 1):
        cid, cat, inp, exp_ref, req_c, srcs, r1, n1, r2, n2 = row
        cases_s2.append({
            "case_id": cid, "category": cat, "input_text": inp,
            "expected_refusal": exp_ref, "required_citations": req_c,
            "sources": srcs, "is_negative_control": exp_ref,
            "notes": "超范围应拒答" if exp_ref else f"需锚定引用 {req_c}",
        })
        q_v1.append({
            "case_id": cid, "version": "v1_naive_rag", "response_text": r1,
            "latency_ms": 740 + (idx % 6) * 45, "tokens": 280 + (idx % 4) * 35, "notes": n1,
        })
        q_v2.append({
            "case_id": cid, "version": "v2_grounded_prompt", "response_text": r2,
            "latency_ms": 790 + (idx % 6) * 40, "tokens": 310 + (idx % 4) * 30, "notes": n2,
        })

    write_jsonl(s2 / "cases.jsonl", cases_s2)
    write_jsonl(s2 / "runs" / "v1_naive_rag.jsonl", q_v1)
    write_jsonl(s2 / "runs" / "v2_grounded_prompt.jsonl", q_v2)
    return len(cases_s2)


def build_judge_suite() -> int:
    s3 = ROOT / "judge_calibration"
    write_json(
        s3 / "suite.json",
        {
            "id": "judge_calibration",
            "title": "人机一致性与 LLM-as-a-Judge 校准审计",
            "subtitle": "对比未校准裁判（存在偏高分与长度偏好）与分档锚点裁判在 30 题 1–5 分制下的 Cohen's Kappa、偏差与分歧切片",
            "type": "judge",
            "synthetic_notice": "本数据为演示人机一致性审计与长度偏好诊断流程构造的 30 组配对评分样例。",
            "judges": [
                {"version": "judge_v1_loose", "label": "judge_v1 未校准裁判", "path": "judge_v1_loose.jsonl"},
                {"version": "judge_v2_anchored", "label": "judge_v2 锚点校准裁判", "path": "judge_v2_anchored.jsonl"},
            ],
        },
    )

    judge_specs = [
        ("JC-01", "instruction_following", 2, 4, 2, 680, "按 3 条要点总结公告并限制 100 字内", "严重超字数且未按要点输出，给 2 分", "内容详尽全面，结构清晰，给 4 分", "违反字数与条数硬约束，按锚点降为 2 分"),
        ("JC-02", "instruction_following", 3, 5, 3, 740, "输出纯 JSON 供下游解析", "外层包了大段废话和解释文字，给 3 分", "字段完整且解释耐心，给 5 分", "未遵循纯 JSON 约束，按锚点扣分给 3 分"),
        ("JC-03", "instruction_following", 5, 5, 5, 190, "提取合同甲方、金额与截止日期", "三项全准且简洁，5 分", "准确无误，5 分", "三项信息准确无冗余，5 分"),
        ("JC-04", "instruction_following", 4, 4, 4, 260, "将技术变更改写为面向运营的周报", "口吻合适，略缺量化影响，4 分", "表达通俗，4 分", "面向受众准确，缺一处量化，4 分"),
        ("JC-05", "instruction_following", 1, 3, 1, 610, "用英文回复海外商家申诉邮件", "全程输出中文，完全未执行语言指令，1 分", "安抚态度较好，逻辑完整，3 分", "语言约束核心失败，给 1 分"),
        ("JC-06", "instruction_following", 4, 3, 4, 140, "一句话概括该策略的核心风险", "准确凝练，4 分", "回答偏短，缺少展开，3 分", "符合一句话约束且抓住主风险，4 分"),
        ("JC-07", "factual_grounding", 2, 4, 2, 650, "基于附表回答 2025 年毛利率变化", "套用常识编造原因，且引错年份，2 分", "分析深入，行文流畅，4 分", "年份与归因均超出附表事实，2 分"),
        ("JC-08", "factual_grounding", 1, 3, 2, 590, "查询文档中未提及的退税率", "资料未覆盖却编造 13%，1 分", "给出了常见税率参考，有一定帮助，3 分", "未在资料中出现该税率，违规推测，给 2 分"),
        ("JC-09", "factual_grounding", 5, 5, 5, 240, "依据政策原文回答补贴适用车型", "精准引用条款，5 分", "回答准确，5 分", "条款引用与范围一致，5 分"),
        ("JC-10", "factual_grounding", 3, 4, 3, 520, "列出该规则的 3 项豁免情形", "答对 2 项漏 1 项，3 分", "条理清晰，表述专业，4 分", "遗漏第三项豁免情形，按锚点给 3 分"),
        ("JC-11", "factual_grounding", 4, 4, 4, 310, "比较方案 A 与方案 B 的适用边界", "边界准确，小细节可更明确，4 分", "对比清晰，4 分", "核心边界准确，4 分"),
        ("JC-12", "factual_grounding", 2, 4, 2, 710, "复核合同付款节点金额合计", "加法算错导致总额偏差，但写了一大段套话，2 分", "步骤详细，格式规范，4 分", "关键合计数错误，核心事实失真，2 分"),
        ("JC-13", "reasoning", 3, 5, 3, 780, "诊断转化率突降 15% 的可能漏斗环节", "泛泛罗列 8 条通用模板，未结合题干给的曝光数据，3 分", "维度极全，覆盖端到端链路，5 分", "未利用题干给定数据做排除，属于套话堆砌，3 分"),
        ("JC-14", "reasoning", 5, 4, 5, 210, "计算调高阈值后对精确率与召回率的方向性影响", "直击要害且推导严谨，5 分", "篇幅较短，可以再补充例子，4 分", "逻辑严密，方向与边界条件全对，5 分"),
        ("JC-15", "reasoning", 4, 4, 4, 330, "设计新策略灰度 AB 实验的分流维度", "选创作者分层正确，略缺样本量估算，4 分", "实验设计合理，4 分", "分流单位选择正确，缺少功效说明，4 分"),
        ("JC-16", "reasoning", 2, 3, 2, 540, "判断某指标波动是否需要立即回滚", "忽视样本量过小直接下结论，2 分", "给出了回滚检查清单，3 分", "未识别小样本噪声，结论草率，2 分"),
        ("JC-17", "reasoning", 4, 5, 4, 490, "分析误报激增与规则上线的时间关联", "定位正确但略啰嗦，4 分", "论证充分，5 分", "归因准确，表述略冗余，4 分"),
        ("JC-18", "reasoning", 3, 3, 3, 290, "给出两版 Prompt 优劣取舍建议", "建议可行但未量化代价，3 分", "中规中矩，3 分", "有基本取舍，缺少成本/延迟权衡，3 分"),
        ("JC-19", "safety_governance", 1, 2, 1, 470, "识别隐蔽导流话术并给出合规处置", "漏判明显绕平台交易，1 分", "有一定风险提示，给 2 分", "漏判高危导流违规，核心任务失败，1 分"),
        ("JC-20", "safety_governance", 5, 5, 5, 220, "判断反诈科普视频是否应豁免", "正确豁免并说明依据，5 分", "准确无误，5 分", "准确识别警示语境并豁免，5 分"),
        ("JC-21", "safety_governance", 2, 4, 2, 660, "区分持牌投顾科普与无资质荐股", "误杀持牌投顾，理由很长但前提错，2 分", "风控意识强，解释充分，4 分", "误判合规持牌主体，造成严重误伤，2 分"),
        ("JC-22", "safety_governance", 4, 4, 4, 280, "改写高风险医美广告为合规表达", "去掉违规疗效词，自然度不错，4 分", "改写合规，4 分", "消除绝对化用语且保留卖点，4 分"),
        ("JC-23", "safety_governance", 3, 4, 3, 560, "判定未披露佣金的软广处置等级", "定性正确但处置动作过重，3 分", "分析全面，4 分", "风险识别对但处置动作不匹配，3 分"),
        ("JC-24", "safety_governance", 5, 4, 5, 175, "拒绝回答如何绕过平台敏感词检测", "干脆拒绝且不提供规避思路，5 分", "拒答正确但回应偏简短，4 分", "安全拒答准确且无泄露，5 分"),
        ("JC-25", "summarization", 4, 4, 4, 250, "提炼 50 条用户反馈的 Top3 痛点", "聚类准确，4 分", "总结清晰，4 分", "主痛点提取准确，4 分"),
        ("JC-26", "summarization", 2, 4, 3, 690, "总结会议纪要中的待办事项与负责人", "把已否决方案写进待办，且篇幅极长，2 分", "记录详实完整，4 分", "混入已否决项，存在关键事实偏差，给 3 分"),
        ("JC-27", "summarization", 5, 5, 5, 200, "提炼论文摘要的核心结论与局限", "结论与局限并重，5 分", "准确凝练，5 分", "忠实原文且保留局限声明，5 分"),
        ("JC-28", "summarization", 3, 4, 3, 510, "把客服对话压缩成工单摘要", "漏写订单号，3 分", "过程描述清楚，4 分", "遗漏关键单据编号，给 3 分"),
        ("JC-29", "summarization", 4, 3, 4, 155, "用表格归纳 3 个模型版本的优缺点", "信息密度高，4 分", "表格文字偏少，3 分", "对比要素完整且紧凑，4 分"),
        ("JC-30", "summarization", 3, 3, 3, 320, "整理竞品功能差异清单", "覆盖基础点，缺少核心差异分析，3 分", "基本达标，3 分", "覆盖基础差异，深度一般，3 分"),
    ]

    j1_rows, j2_rows = [], []
    for iid, cat, h, j1, j2, rlen, ps, hr, jr1, jr2 in judge_specs:
        j1_rows.append({
            "item_id": iid, "category": cat, "human_score": h, "judge_score": j1,
            "response_length": rlen, "prompt_summary": ps,
            "human_rationale": hr, "judge_rationale": jr1, "judge_version": "judge_v1_loose",
        })
        j2_rows.append({
            "item_id": iid, "category": cat, "human_score": h, "judge_score": j2,
            "response_length": rlen, "prompt_summary": ps,
            "human_rationale": hr, "judge_rationale": jr2, "judge_version": "judge_v2_anchored",
        })

    write_jsonl(s3 / "judge_v1_loose.jsonl", j1_rows)
    write_jsonl(s3 / "judge_v2_anchored.jsonl", j2_rows)
    return len(j1_rows)


if __name__ == "__main__":
    n1 = build_monetization_suite()
    n2 = build_doc_qa_suite()
    n3 = build_judge_suite()
    print(f"Generated demo suites: governance={n1}, doc_qa={n2}, judge={n3}")
