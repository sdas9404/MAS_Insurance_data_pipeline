# Driver population demographics: literature and data basis

Scope: 300 synthetic drivers (10 trips each) simulated on the SUMO network around Western University, London, Ontario. Attributes are behavioural descriptors used to shift SUMO driver parameters (tau, speedFactor, sigma). They are not inputs to the risk-score model.

## 1. Evidence grades

- **A: official figure.** Taken from an MTO or Statistics Canada table, with the source given. Province-wide unless stated.
- **B: direction supported.** The literature supports the direction of an effect, but gives no usable population share.
- **C: assumption.** No retrieved source gives the number. It is a modelling choice and must be stated as one in any write-up.

## 2. Target distribution (n = 300)

Targets are from MTO Drivers' Annual Statistics 2021: Ontario active licensed drivers as at 31 December 2021, total 10,877,259 (source in section 6). They are a provincial proxy for the Western area, not a local count.

| Attribute | Level | MTO share | Target | Grade |
|---|---|---|---|---|
| Age | young (16-24) | 12.38% | 37 | A (proxy) |
| Age | middle (25-64) | 68.26% | 205 | A (proxy) |
| Age | old (65+) | 19.36% | 58 | A (proxy) |
| Gender | F | 48.34% | 145 | A (proxy) |
| Gender | M | 51.66% | 155 | A (proxy) |
| Age x gender | young F / young M | 5.73% / 6.65% | 17 / 20 | A (proxy) |
| Age x gender | middle F / middle M | 33.25% / 35.01% | 100 / 105 | A (proxy) |
| Age x gender | old F / old M | 9.37% / 9.99% | 28 / 30 | A (proxy) |
| Experience | G1 | 6.75% | 20 | A (MTO composite class G1) |
| Experience | G2 | 7.82% | 23 | A (MTO composite class G2) |
| Experience | G (full) | 85.43% | 257 | A (remainder of MTO total) |
| Risk nature | averse / neutral / seeking | Age-band split from the Gemini synthesis, anchored on Holt & Laury (2002) via Anderson & Mellor (2008) p. 12 and Dohmen et al. (2011) working paper p. 15 (section 3.4) | 229 / 45 / 26 | C (age-band assumption; anchor figures checked) |

Counts are fixed by largest-remainder rounding. Age, gender and age x gender counts match the MTO shares. G1 and G2 counts are allocated to each age x gender cell from the MTO composite-class counts, scaled to the sample.

## 3. Justification by attribute

### 3.1 Age

The MTO table gives 12.4% of Ontario licensed drivers aged 16-24, 68.3% aged 25-64 and 19.4% aged 65+. The largest single group is 25-34 at 18.4% (table L01).

**Why not 60% young.** No source retrieved supports a young share anywhere near 60%, including the university catchment. The 2021 MTO figure is the best available evidence, and it is much lower than the 60% example.

**Decision: no university uplift.** The provincial MTO shares are used as they are. No source retrieved quantifies a university-area uplift in the 16-24 share, and the Western enrolment figures vary too much between sources to use. The UWO budget town hall deck (Nov 2024, slide 5) gives 41,027 FTEs for 2024-25 (30,646 full-time undergraduate, 7,221 full-time graduate, 3,160 part-time FTEs), with no age breakdown in its text: https://www.provost.uwo.ca/pdf/budget_townhall_nov2024.pdf. Other websites give 26,951 full-time undergraduates and 42,978 headcount, so the totals differ by source. If an uplift is wanted later, it must be added as a separate, labelled assumption, justified by the census tract data below.

**Census gap.** The 2021 Census Profile for the census tracts around Western, filtered to ages 15-24 and 65+, would give a local share. It was not retrieved. Source: https://www150.statcan.gc.ca/n1/en/catalogue/98-401-X2021021.

### 3.2 Gender

The MTO table gives 48.3% female and 51.7% male licensed drivers (table L01). The population base in the 2021 census for London's urban area is 51% female (https://citypopulation.de/en/canada/ontario/_/UA0480__london). The MTO table is used because it is for licensed drivers.

Direction of the behavioural effect (grade B):
- Sensation seeking is higher in men, mainly on the Thrill and Adventure Seeking subscale (Ball 1984, and a meta-analysis of 72 SSS-V studies: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3757272/).
- Ontario survey data show young male drivers at higher fatal-crash risk, with about half the male-female gap attributed to fatality rates and the rest to exposure. The evidence is dated (https://www.researchgate.net/publication/13636669_Are_Female_Drivers_Safer_An_Application_of_the_Decomposition_Method).
- A 2012/2014 Ontario survey of 16-19-year-olds found teen boys reported more risky driving than girls (https://www.researchgate.net/publication/281587794_Prevalence_of_texting_while_driving_and_other_risky_driving_behaviors_among_young_people_in_Ontario_Canada_Evidence_from_2012_and_2014).

Gender is weighted below age and experience in the parameter model.

### 3.3 Experience (G1 / G2 / G)

The 2021 report's composite licence-class table (DCS-L06, pages 88-126) gives G1 and G2 counts by age group and gender. These are the source for the experience targets (grade A):

| Licence class | Total | Share of licensed drivers |
|---|---|---|
| G1 | 734,452 | 6.75% |
| G2 | 850,560 | 7.82% |
| G (remainder) | 9,292,247 | 85.43% |

Findings from the table:
- **G2 is not a young-only class.** 27.5% of G2 holders are aged 25-34, and G2 holders run through age 45-54. G1 is similar: 27.6% of G1 holders are aged 25-34. The earlier assumption that G1 and G2 only occur among young drivers was wrong, and has been removed.
- **Within young drivers,** G1 is 25.2% of young men and 31.1% of young women, and G2 is 33.2% and 32.5%.
- **Cross-check.** MTO's separate "Novice" licence status count (1,613,567) is within 1.8% of G1 plus G2 (1,585,012). So the earlier novice mapping was a reasonable proxy, and the composite table is now used in its place. The status table's definition is still not written in the report, so the match is inferred from the totals.

The G1 and G2 counts are allocated per age x gender cell, scaled to the 300-driver sample. Result: 20 G1 and 23 G2. The remaining drivers are full G.

**Other evidence (grade B).**
- Ontario requires G1 and then G2 before full G (Ontario licence structure, MTO handbook: https://www.ontario.ca/document/official-mto-drivers-handbook/getting-your-drivers-licence).
- Driver education is associated with fewer crashes in the first two years (Grade 11-12 cohort: https://pubmed.ncbi.nlm.nih.gov/16112070/).
- Among Ontario student drivers, G2 and full-licence holders reported more risky driving than G1 holders (https://www.tandfonline.com/doi/full/10.1080/15389588.2018.1491038).

### 3.4 Risk nature (risk-averse / neutral / seeking)

No retrieved source gives a licensed-driver share for these three categories, so the shares are an assumption by age band (grade C). Two anchor figures were checked in their papers (below). The literature supports the direction of the effects only (grade B):

- **Age:** Sensation seeking peaks at 16-19 and declines with age in national comparisons (Zuckerman et al. 1978, reviewed by Ball 1984: https://bpspsychub.onlinelibrary.wiley.com/doi/abs/10.1111/j.2044-8295.1984.tb01897.x).
- **Sex:** Men score higher, especially on Thrill and Adventure Seeking (meta-analysis, above).
- **Risky driving:** Thrill and adventure seeking and boredom susceptibility are the subscales most linked to speeding and dangerous driving among young drivers (https://www.sciencedirect.com/science/article/abs/pii/S0001457513003977; https://public-pages-files-2025.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2023.1058927/pdf).

**Shares: set by age band.** Young (16–24) uses the Holt & Laury baseline: 66% risk-averse, 26% risk-neutral, 8% risk-seeking, from 212 subjects (undergraduates, MBA students and faculty). Anderson & Mellor (2008) report this split on p. 12 of their working paper (https://economics.wm.edu/wp/cwm_wp59rev.pdf). The original paper, https://doi.org/10.1257/000282802762024700, was not read. Middle (25–64) and old (65+) use the general-adult split of 78% / 13% / 9% from a lottery experiment with 450 representative German adults. This was checked in the 2009 working-paper copy of Dohmen et al. (pp. 4 and 15). The 2011 article, https://doi.org/10.1111/j.1542-4774.2011.01015.x, was not read. No 65+ figure was found, so old uses the middle split. Risk depends on age band only; gender is handled in the parameter step. The shares come from a Gemini deep-research synthesis. Its citation numbering and other figures do not match their sources, so only the two anchor figures are relied on. Result: young 24 / 10 / 3, middle 160 / 27 / 18, old 45 / 8 / 5 (averse / neutral / seeking; 229 / 45 / 26 overall). The earlier assumed shares (young 0.20/0.45/0.35, middle 0.30/0.55/0.15, old 0.40/0.50/0.10, with a 0.05 gender shift) were removed, because no source supported them.

No validated SSS-V cut-offs or normative percentile tables were found, so any mapping from sensation-seeking scores to these three categories is a design choice.

**Attempts to find a sourced split (all unsuccessful for population shares):**
- Driver-behaviour cluster studies would give empirical risk groups. Vardaki & Yannis (2013, J. Safety Res. 46:1-11, doi 10.1016/j.jsr.2013.03.001; PubMed: https://pubmed.ncbi.nlm.nih.gov/23932680/) cluster 601 Greek drivers into three groups, but the abstract gives no cluster proportions or age and sex breakdown. The full text was not accessible.
- A 2026 ScienceDirect clustering study (https://www.sciencedirect.com/science/article/pii/S2590198226002320), a ResearchGate clustering study (https://www.researchgate.net/publication/330605330_Clustering_Analysis_of_Drivers_Based_on_Behavioral_Characteristics_Regarding_Road_Safety) and an open-access Egyptian attitude study (https://doaj.org/article/d6ca624533b1487795ed396940ae441c) all returned HTTP 403.
- A search snippet reported Egyptian driver clusters of 51.7% rule-followers, 23.3% safety-precaution violators and 25.0% tendency-to-violate. This is unverified: the source page could not be read, and it is a different country and questionnaire. It has not been used.
- Canadian self-report speeding data (TIRF Road Safety Monitor) gave no age-by-sex breakdown in the pages reached.

## 4. Generated file

- Generator: `src/population/generate_drivers.py` (seed 1001)
- Output: `data/population/drivers_300.csv`
- Columns: `driver_id`, `age_group`, `gender`, `experience`, `risk_nature`
- `risk_nature` is set from `RISK_BAND_SHARES` in the generator (section 3.4). Risk uses its own random stream, so the other columns stay the same when the shares change.
- Reproduce with: `.venv/bin/python -m src.population.generate_drivers`

Changing any share in the generator requires updating this document in the same change.

## 5. Gaps

1. **2023 MTO age and licence-class tables.** Not retrieved. The 2023 preliminary PDFs on ontario.ca returned HTTP 403. The 2022 PDF on data.ontario.ca (28 MiB) is over the fetch size limit. A search found no 2023 Drivers' Annual Statistics report, and MTO notes that the 2023 licensed-driver count came from a new data source, so it may not be comparable with 2021. To update the targets, a local copy of the 2022 PDF would work with the same text extraction used for 2021.
2. **Local census data.** Tract-level 2021 age and sex figures for the Western area are not retrieved (section 3.1).
3. **Definition of "Novice" status code.** Not stated in the report. The composite G1 and G2 table is used instead, and it matches the status counts within 1.8% (section 3.3).
4. **Risk shares.** Set by age band from the Gemini synthesis, with two anchor figures checked (section 3.4). The synthesis's other figures and citations are not verified, and no sourced licensed-driver split by risk was found.
5. **Canadian study of university students and risky driving.** None found.
6. **Primary sources for the risk effect.** Zuckerman, Eysenck & Eysenck (1978), J. Consult. Clin. Psychol. 46, 139-149, and the German norms paper (Diagnostica 49, DOI 10.1026//0012-1924.49.2.61) were not retrieved in full.

## 6. Sources

- MTO Drivers' Annual Statistics 2021, Ontario (licensed drivers as at 31 Dec 2021, tables L01, L01F, L01M): https://data.ontario.ca/dataset/driver-population-statistics/resource/a50dbdbe-c034-4fb6-beae-b54de7a5acd3 (direct PDF: https://data.ontario.ca/dataset/5e55833e-0198-4ca2-9090-e6f878316c26/resource/a50dbdbe-c034-4fb6-beae-b54de7a5acd3/download/2021_driver_annual_statistics.pdf)
- MTO dataset landing page (lists 2016-2022 reports): https://data.ontario.ca/dataset/5e55833e-0198-4ca2-9090-e6f878316c26
- City of London urban-area population by age (third-party tabulation of StatCan): https://citypopulation.de/en/canada/ontario/_/UA0480__london
- Western enrolment (deck, slide 5: 41,027 FTEs for 2024-25): https://www.provost.uwo.ca/pdf/budget_townhall_nov2024.pdf
- Sensation seeking: https://bpspsychub.onlinelibrary.wiley.com/doi/abs/10.1111/j.2044-8295.1984.tb01897.x ; https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3757272/
- Gender and crash risk: https://www.researchgate.net/publication/13636669_Are_Female_Drivers_Safer_An_Application_of_the_Decomposition_Method ; https://www.researchgate.net/publication/281587794_Prevalence_of_texting_while_driving_and_other_risky_driving_behaviors_among_young_people_in_Ontario_Canada_Evidence_from_2012_and_2014
- Graduated licensing: https://www.ontario.ca/document/official-mto-drivers-handbook/getting-your-drivers-licence ; https://pubmed.ncbi.nlm.nih.gov/16112070/ ; https://www.tandfonline.com/doi/full/10.1080/15389588.2018.1491038
- Risky driving subscales: https://www.sciencedirect.com/science/article/abs/pii/S0001457513003977 ; https://public-pages-files-2025.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2023.1058927/pdf

## 7. Research log

All searches returned search-result snippets unless a page was fetched. Where a figure came from a secondary site, that is noted.

**Web searches**

| ID | Query topic | Result | Used for |
|---|---|---|---|
| S1 | StatCan 2021 census, London age and sex | No official CMA age-sex table. Third-party tabulation only (citypopulation.de). | Population cross-check: urban-area 65+ share 17.7% |
| S2 | Western enrolment by age | Totals from 26,951 to 42,978 by source, no age breakdown | Decision: no university uplift |
| S3 | Census tracts around Western, ages 20-24 | Nothing at tract level | Gap (census data) |
| S4 | Ontario G1, G2, G licence holders | Secondary (g1.ca): G1 8.1% of licensed women, 2022 | Context only; superseded by MTO 2021 |
| S5 | Ontario licensed drivers by age, 2023 | 2023 totals conflict between MTO versions; 2022 age tables exist | Led to the fetch attempts (F1-F5) |
| S6 | MTO "novice" definition, G1/G2 rules | No official definition found; G1 and G2 each at least 12 months (secondary) | Meaning of G1 and G2; confirmed by table totals (F6) |
| S7 | Ontario Drivers' Annual Statistics 2023 formats | PDFs only, no XLSX or CSV; no 2023 report found | Gap statement |
| S8 | Sensation seeking and risky driving | Young men highest; thrill seeking and boredom susceptibility linked to speeding | Risk direction only (grade B) |
| S9 | Gender differences in risky driving | Men higher fatal-crash involvement (dated Ontario data); Ontario teen boys report more risky driving | Gender weighted below age and experience (direction only) |
| S10 | University students, G1/G2, Canada | No university study found. Ontario high-school studies: G2 and full-licence holders report more texting and cannabis driving; driver education linked to fewer crashes | Experience direction (grade B); confirms gap |
| S11 | Census tracts near Western, 20-24 | Nothing usable | Gap |
| S12 | SSS-V normative distribution | No validated cut-offs or percentiles; age decline; men higher | Confirms risk mapping is a design choice |
| S13 | Driver-behaviour (DBQ) clusters | Iranian study (800 drivers, 3 clusters, no sizes); Egyptian snippet 51.7/23.3/25.0 (unverified); Greek study (601) | Risk gap; not used |
| S14 | TIRF Road Safety Monitor, speeding by age and sex | Acceptance by age (secondary, 2025); Transport Canada speeding fatalities by age (crash data); no self-report age-sex table | Direction only; not used |
| S15 | Latent-class and open-access cluster studies | No open-access paper with proportions by age and sex | Risk gap; not used |

**Fetches and file reads**

| ID | Source | Result | Used for |
|---|---|---|---|
| F1 | data.ontario.ca MTO dataset page | 7 PDF reports, 2016 to 2022; no CSV or XLSX | Gap check |
| F2 | MTO 2022 PDF (28 MiB) | Over the fetch size limit | Not used |
| F3 | ontario.ca 2023 preliminary PDFs (two URLs) | HTTP 403 | Not used |
| F4 | ontario.ca 2022 annual report | HTTP 403 | Not used |
| F5 | Transport Canada T45-3 2023 | Archive interstitial page, not the PDF | Not used |
| F6 | MTO Drivers' Annual Statistics 2021 PDF (2 MiB, 291 pages), extracted locally | Tables L01 (age by gender), L01F and L01M (novice status), L04 and L05 (class totals), L06 (G1 and G2 by age and gender) | Main source for age, gender, age x gender, and G1, G2, G |
| F7 | Vardaki & Yannis (2013), PubMed abstract | 601 Greek drivers, three clusters, no proportions | Risk gap |
| F8 | ScienceDirect 2026 clustering study | HTTP 403 | Not used |
| F9 | ResearchGate clustering study | HTTP 403 | Not used |
| F10 | DOAJ Egyptian attitude study | HTTP 403 | Not used |

## 8. Decision-to-evidence map

| Decision | Value in file | Evidence | Grade and limits |
|---|---|---|---|
| Young (16-24) share | 37 drivers (12.4%) | MTO L01 (F6): 1,346,749 of 10,877,259 | A. Province-wide proxy for the Western area. |
| Not 60% young | Rejected | S1, S2, F6: no source supports anything near 60%; the largest group is 25-34 at 18.4% | Replaces the earlier 20% assumption |
| No university uplift | None applied | S2 (enrolment totals and no age split), S3 and S11 (no tract data); user decision | Recorded decision |
| Middle (25-64) share | 205 drivers (68.3%) | MTO L01 (F6) | A |
| Old (65+) share | 58 drivers (19.4%) | MTO L01 (F6) | A. Not directly comparable with S1 (17.7%, a London urban-area population share, not provincial licensed drivers). The earlier note that licensed-driver shares would be lower is not supported. |
| Gender split | 145 F, 155 M | MTO L01 (F6): 48.3% F, 51.7% M of licensed drivers | A. The census 51% female (S1) is a population figure, not licensed drivers. |
| Age x gender cells | 17, 20, 100, 105, 28, 30 | MTO L01 joint table (F6) | A. Uses the joint table, so independence is not assumed. |
| G1, G2, G counts | 20, 23, 257 | MTO L06 composite classes by age and gender (F6). Novice status (L01F and L01M) within 1.8% of G1 plus G2. Meaning of G1 and G2 from S6. | A. G2 is not confined to young drivers (F6). The G remainder includes small motorcycle-combined classes. |
| Gender weighted below age and experience | Parameter-model design | S8, S9 (direction only) | B. Weights are not sourced. |
| Risk nature | 229 / 45 / 26 (averse / neutral / seeking), set by age band (section 3.4) | Young: Holt & Laury baseline via Anderson & Mellor (2008) p. 12. Middle and old: Dohmen et al. (2011) working paper p. 15 | C. Age-band assumption; no licensed-driver split found |

## 9. Justification by decision, with references

Population shares come from official data, not from research papers. The papers below support the direction of effects. They do not establish any population share. A reviewer should be told this directly.

| Decision | Value | Why this choice | Supporting references | What is missing |
|---|---|---|---|---|
| Base population: licensed drivers | Ontario licensed drivers, 31 Dec 2021 | The simulated agents are licensed drivers, so the base should be licensed drivers, not all residents. MTO publishes licensed-driver counts by age, sex and licence class in one report. | MTO, *Drivers' Annual Statistics 2021* (https://data.ontario.ca/dataset/driver-population-statistics/resource/a50dbdbe-c034-4fb6-beae-b54de7a5acd3) | No paper. This is a method choice. |
| Age bands | Young 16–24; middle 25–64; old 65+ | Bands follow MTO's age groups (16–17, 18–20 and 21–24 combined into 16–24; 25–64; 65+). Sensation seeking declines with age (Zuckerman et al. 1978; Ball et al. 1984), so young and old are kept separate. | MTO 2021; Ball, Farnill & Wangeman (1984), https://doi.org/10.1111/j.2044-8295.1984.tb01897.x; Zuckerman, Eysenck & Eysenck (1978), https://doi.org/10.1037/0022-006x.46.1.139 | The edges are an analyst choice. No paper sets them. The literature peak is 16–19 (Jonah 1997), narrower than our 16–24 group. |
| Young share: 37 drivers (12.4%) | 1,346,749 of 10,877,259 licensed drivers aged 16–24 | The official share of licensed drivers in this age band. It replaces the earlier 20% assumption because official data should set the base. The 60% example is not supported by any source; the largest group is 25–34 at 18.4%. | MTO 2021, table L01 | Province-wide, not the Western area. No source gives a local share. |
| No university uplift | None | Western enrolment figures disagree: the deck gives 41,027 FTEs (slide 5), other websites give 26,951 and 42,978, and no source gives an age split, so no uplift can be estimated. Your decision. | UWO Provost, budget town hall deck (Nov 2024), slide 5, https://www.provost.uwo.ca/pdf/budget_townhall_nov2024.pdf | No paper or census tract data for the area. |
| Middle and old shares: 205 (68.3%) and 58 (19.4%) | Residual of the age table | Same MTO source as the young share. | MTO 2021, table L01 | No paper. |
| Gender: 145 female, 155 male | 48.3% female, 51.7% male of licensed drivers | Licensed-driver counts, not population. The 2021 census shows 51% female for London's urban area, but that is the whole population, including non-drivers. | MTO 2021, table L01; census figure from https://citypopulation.de/en/canada/ontario/_/UA0480__london (third-party) | No paper gives a licensed-driver gender share. Gender effects on behaviour are for the later parameter step: Cross et al. (2013), https://doi.org/10.1038/srep02486; Li et al. (1998), https://doi.org/10.1097/00001648-199807000-00006; Tucker et al. (2015), https://doi.org/10.1016/j.aap.2015.07.011 |
| Age × gender cells: 17, 20, 100, 105, 28, 30 | Joint table | Uses MTO's joint age-by-gender counts, so the sample does not assume age and gender are independent. | MTO 2021, table L01 | Method choice. |
| Experience: 20 G1, 23 G2, 257 full G | G1 6.75%, G2 7.82% of licensed drivers | MTO's composite licence-class counts by age and gender. G2 is not confined to young drivers (27.5% are aged 25–34). Cross-check: MTO's separate novice-status count is within 1.8% of G1 plus G2. | MTO 2021, tables L04–L06 and L01F/L01M. Ontario graduated-licence rules: MTO driver's handbook, https://www.ontario.ca/document/official-mto-drivers-handbook/getting-your-drivers-licence | The G remainder includes small motorcycle-combined classes. No paper gives the G1/G2 share. |
| Experience affects behaviour (later parameter step) | Direction only | G1 and G2 differ in behaviour. Driver education is linked to fewer crashes. | Zhao et al. (2006), https://doi.org/10.1016/j.aap.2005.06.019; Cook et al. (2018), https://doi.org/10.1080/15389588.2018.1491038 | Both are Ontario student or teen samples, not the full driver population. Cook et al. is from abstract and snippet only. |
| Age and gender affect risk direction (later parameter step) | Direction only | Young men report more sensation seeking and more risky driving. | Jonah (1997), https://doi.org/10.1016/s0001-4575(97)00017-1; Cross et al. (2013), https://doi.org/10.1038/srep02486; Hatfield et al. (2014), https://doi.org/10.1016/j.aap.2013.09.028; Aluja et al. (2023), https://doi.org/10.3389/fpsyg.2023.1058927 | Not used for population shares. Full texts of Jonah and Hatfield not read. |
| Risk nature | 229 / 45 / 26 by age band | Age-band assumption from the Gemini synthesis; the two anchor figures are checked | Holt & Laury (2002), https://doi.org/10.1257/000282802762024700, via Anderson & Mellor (2008) p. 12; Dohmen et al. (2011) working paper p. 15 | No licensed-driver split by risk; no 65+ figure; gender effects are for the parameter step. |
| 300 drivers × 10 trips | Design choice | 100 drivers gave about two drivers per demographic cell, too few to match census margins. 300 gives about six. | None | Design choice, not literature-based. |

## 10. London-specific check on the young share

The 12.4% young share is a provincial figure (section 9). This section checks it against London. No licensed-driver age table for London was found; StatCan's CMA-level 2021 Census Profile pages returned HTTP 403. So the check uses population age structure, which StatCan publishes for London.

**Data.** StatCan table 17-10-0135-01, population estimates on 1 July by CMA (2016 boundaries; marked inactive, so it is archived). Ontario comes from table 17-10-0005-01 (1 July by age and sex). Both are population estimates, not census counts. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1710013501 and https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1710000501

| Year | Area | Total population | Aged 16–24 | Share aged 16–24 |
|---|---|---|---|---|
| 2021 | London CMA | 557,394 | 65,677 | 11.78% |
| 2021 | Ontario | 14,842,488 | 1,652,968 | 11.14% |
| 2022 | London CMA | 574,238 | — | — |
| 2022 | Ontario | 15,155,192 | — | — |

Shares for 2022 use the 15–24 band only (13.02% London, 12.43% Ontario; 16–24 not computed). For 2021, 16–24 is used so it matches the licence age.

**Method.** The Ontario licensed share of 16–24 drivers is 12.38% (MTO 2021, table L01). If London's licensing rate by age matches Ontario's, London's licensed share is the provincial share scaled by the population ratio:

12.38% × (11.78% ÷ 11.14%) = **13.10%** (London estimate)

**Result.** London's estimated share (13.1%) is about 0.7 percentage points above the provincial 12.4%. For 300 drivers that is 39 young drivers instead of 37. The provincial figure is therefore a reasonable, slightly conservative choice, and the difference is small.

**Limits.**
- The population ratio assumes licence-holding rates by age are the same in London and Ontario. No source tests that assumption.
- The data are 1 July 2021 estimates. The MTO figure is at 31 December 2021, so the two dates differ slightly.
- Table 17-10-0135-01 uses 2016 CMA boundaries. Whether London's boundary changed for 2021 was not checked.
- The 2021 census count for London CMA (third-party figure: 543,551) is lower than the July 2021 estimate (557,394). The estimate adjusts for census undercoverage.
- The 2021 Census Profile for London, the most direct source, could not be read (HTTP 403).

**Decision: keep 12.4% (provincial MTO share, 37 young drivers).** The London-adjusted estimate (13.1%, 39 drivers) is recorded here as a sensitivity check. The difference is about 0.7 percentage points, within the uncertainty listed above.
