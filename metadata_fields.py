"""Generate LiteratureKing's Chinese item editor. Stable keys support older libraries."""
from pathlib import Path
import json

FIELDS = """
title 原题名
abstractNote 内容提要
DOI DOI
publicationTitle 来源刊物
date 日期
ISSN ISSN
ISBN ISBN
journalAbbreviation 期刊简称
volume 卷
issue 期
pages 起止页
numPages 总页数
edition 版本
publisher 出版机构
place 出版地
language 语种
shortTitle 简称
series 丛书或系列
seriesNumber 系列编号
seriesTitle 系列名称
section 版面或章节
extra 补充信息
archive 馆藏机构
archiveLocation 馆藏位置
libraryCatalog 目录来源
callNumber 索取号
rights 权利说明
url 资源地址
accessDate 访问日期
citationKey 文献引用键
affiliation 作者单位
keywords 主题词
pmid PMID
pmcid PMCID
arxiv arXiv编号
bookTitle 收录书名
conferenceName 会议
proceedingsTitle 论文集
institution 出具机构
reportNumber 报告编号
reportType 报告类别
university 学位授予单位
thesisType 学位类别
repository 存储库
repositoryLocation 存储位置
versionNumber 版本标识
format 载体格式
organization 组织
number 编号
websiteTitle 站点
websiteType 页面类别
blogTitle 博客
forumTitle 论坛
postType 帖子类别
dictionaryTitle 词典名
encyclopediaTitle 百科全书名
programmingLanguage 编程语言
system 适用系统
company 企业
assignee 受让方
patentNumber 专利号
applicationNumber 申请号
filingDate 提交日期
issueDate 发布日
country 所在国家
priorityNumbers 优先权号
references 引用说明
legalStatus 法律状态
court 审判机构
docketNumber 案号
dateDecided 裁决日期
code 法规汇编
codeNumber 法规号
publicLawNumber 公法编号
dateEnacted 颁布日期
legislativeBody 立法机关
session 届次
billNumber 法案编号
committee 委员会
meetingName 活动名称
presentationType 报告形式
runningTime 时长
studio 制作方
network 播出平台
programTitle 节目
episodeNumber 集数
label 发行厂牌
artworkSize 尺寸
artworkMedium 创作材料
scale 比例
mapType 地图类别
interviewMedium 采访形式
letterType 信件类别
manuscriptType 稿件类别
genre 体裁
"""
ROLES = """
author 作者
editor 编辑
translator 译者
contributor 其他贡献者
bookAuthor 原书作者
seriesEditor 丛书主编
reviewedAuthor 被评作品作者
programmer 开发者
inventor 发明人
attorneyAgent 专利代理人
director 导演
producer 制片人
scriptwriter 编剧
castMember 演员
presenter 报告人
interviewee 受访者
interviewer 采访者
recipient 收件人
artist 创作者
performer 表演者
composer 作曲者
cartographer 制图者
sponsor 提案人
cosponsor 共同提案人
counsel 法律顾问
podcaster 主播
guest 嘉宾
"""
# Each row carries the legacy identifier, display label, principal roles and specialist fields.
KINDS = """
journalArticle 期刊论文 author,editor,reviewedAuthor publicationTitle journalAbbreviation ISSN volume issue pages seriesTitle pmid pmcid
preprint 预印稿 author repository versionNumber arxiv pages
conferencePaper 会议论文 author,editor conferenceName proceedingsTitle pages volume ISBN series
book 书籍 author,editor,seriesEditor ISBN edition volume numPages series seriesNumber
bookSection 书中章节 author,bookAuthor,editor,seriesEditor bookTitle ISBN edition pages volume series
thesis 学位论文 author university thesisType numPages
report 研究报告 author,editor institution reportNumber reportType pages seriesTitle
dataset 数据集 author repository repositoryLocation versionNumber format
computerProgram 软件 programmer company versionNumber programmingLanguage system
patent 专利 inventor,attorneyAgent country patentNumber assignee applicationNumber filingDate issueDate priorityNumbers legalStatus references
standard 标准规范 author,editor organization number edition pages
magazineArticle 杂志文章 author,reviewedAuthor publicationTitle volume issue pages ISSN
newspaperArticle 报刊文章 author publicationTitle section pages ISSN
webpage 网页 author websiteTitle websiteType
blogPost 博客文章 author blogTitle postType
forumPost 论坛内容 author forumTitle postType
dictionaryEntry 词典条目 author,editor dictionaryTitle pages edition volume ISBN
encyclopediaArticle 百科条目 author,editor encyclopediaTitle pages edition volume ISBN
manuscript 未出版稿 author manuscriptType numPages
presentation 会议报告 presenter meetingName presentationType runningTime
document 普通文档 author,editor format numPages
map 地图 cartographer,editor mapType scale edition ISBN
artwork 艺术作品 artist artworkMedium artworkSize
audioRecording 录音 performer,composer,producer label runningTime format
videoRecording 视频资料 director,producer,scriptwriter,castMember studio runningTime format
film 电影 director,producer,scriptwriter,castMember studio genre runningTime
podcast 播客节目 podcaster,guest programTitle episodeNumber runningTime
radioBroadcast 广播节目 director,producer,castMember network programTitle episodeNumber runningTime
tvBroadcast 电视节目 director,producer,scriptwriter,castMember network programTitle episodeNumber runningTime
interview 访谈 interviewee,interviewer interviewMedium runningTime
letter 书信 author,recipient letterType
email 电子邮件 author,recipient
instantMessage 即时通信 author,recipient
bill 议案 sponsor,cosponsor billNumber legislativeBody session code pages
case 司法案例 author,counsel court docketNumber dateDecided pages
hearing 听证材料 author,counsel committee legislativeBody session number pages
statute 法律条文 author code codeNumber publicLawNumber dateEnacted section
"""
def labels(block):
    return dict(row.split(maxsplit=1) for row in block.strip().splitlines())


def metadata():
    fields, roles = labels(FIELDS), labels(ROLES)
    names, items = {}, []
    core = "title abstractNote DOI date affiliation keywords".split()
    tail = "language publisher place shortTitle citationKey rights url accessDate archive archiveLocation libraryCatalog callNumber extra".split()
    for row in KINDS.strip().splitlines():
        kind, name, primary, *special = row.split()
        keys = list(dict.fromkeys(core + special + tail))
        authors = list(dict.fromkeys(primary.split(",") + ["translator", "contributor"]))
        assert set(keys) <= fields.keys() and set(authors) <= roles.keys()
        names[kind] = name
        items.append(dict(itemType=kind, fields=[dict(field=k) for k in keys],
                          creatorTypes=[dict(creatorType=r) for r in authors]))
    assert len(names) == len(items) == 37
    return dict(itemTypes=items, locales={"zh-CN": dict(fields=fields, creatorTypes=roles, itemTypes=names)})


if __name__ == "__main__":
    path = Path(__file__).resolve().parent / "Sources/schema.json"
    path.write_text(json.dumps(metadata(), ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n")
