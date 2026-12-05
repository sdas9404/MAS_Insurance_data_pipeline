# Literature review: strategic trip reporting, Stackelberg games and mechanism design

Scope: sources used for the experiment in `src/mechanismDesignImplementation/` (1 to 6) and further sources used to frame
the strategic and mechanism-design parts of the baseline report (7 to 17). The driver risk label comes from the
earlier risk-model work (`docs/risk_model_literature.docx`), which was not re-reviewed here. The baseline report's
simulator, risk-model and telematics background sources are listed in its own references.

## How the sources were read

The pages were fetched on 2026-12-04 and 2026-12-05 by automated reading tools. For the arXiv papers (1 to 4 and 6) the
assistant saw the first part of the HTML full text word for word and only a machine summary of the rest. The NBER paper
was read as an abstract only. Depth for 7 to 17 is given in the table; "record only" means title, authors, venue and
identifiers were checked but no abstract or text was read.
**Check each source yourself before citing it in a graded or published report.** Claims below are limited to the parts
marked as read.

| # | Source | Depth read |
|---|---|---|
| 1 | Hardt et al., Strategic Classification | Abstract, introduction, model, definitions; rest by summary |
| 2 | Krishnaswamy et al., Classification with Strategically Withheld Data | Abstract, introduction, preliminaries, most method sections; rest by summary or unread |
| 3 | Hossain et al., Strategic Classification With Externalities | Abstract, introduction, model, main theorems; rest by summary |
| 4 | Zrnic et al., Who Leads and Who Follows in Strategic Classification? | Abstract, introduction, Sections 2 and 3.1; rest by summary |
| 5 | Jin and Vasserman, Buying Data from Consumers | Abstract only |
| 6 | Liang et al., Optimal Underreporting and Competitive Equilibrium | Abstract, introduction, model, first theorem; rest by summary |
| 7 | von Stackelberg, Market Structure and Equilibrium | Record only |
| 8 | Brückner and Scheffer, Stackelberg Games for Adversarial Prediction Problems | Abstract (OpenAlex copy) |
| 9 | Shoham and Leyton-Brown, Multiagent Systems | Record only |
| 10 | Myerson, Incentive Compatibility and the Bargaining Problem | Abstract (OpenAlex copy) |
| 11 | Green and Laffont, Partially Verifiable Information and Mechanism Design | Abstract only |
| 12 | Milgrom, Good News and Bad News | Abstract only |
| 13 | Glazer and Rubinstein, On Optimal Rules of Persuasion | Abstract (OpenAlex copy) |
| 14 | Lemaire, La soif du bonus | English summary (OpenAlex copy) |
| 15 | Lemaire, Bonus-Malus Systems | Abstract (OpenAlex copy) |
| 16 | Qi et al., Telematics in Insurance: Challenges and Limitations | The passage on drivers switching tracking off, in the PDF text |
| 17 | GEICO, DriveEasy help centre | The passages on relabelling trips |

## Sources and how they were used

### 1. Strategic classification as a Stackelberg game
Moritz Hardt, Nimrod Megiddo, Christos Papadimitriou, Mary Wootters. *Strategic Classification.* arXiv:1506.06980, 2015.
<https://arxiv.org/abs/1506.06980>. Published in ITCS 2016: <https://doi.org/10.1145/2840728.2840730>

A decision maker publishes a classifier first; the person being classified then changes their input at a cost. The paper
frames this as a Stackelberg competition.

**Used for:** the basic structure of Part 3. The insurer is the leader who commits to a rule, and drivers are followers who
best-respond. Our driver action (withholding trips at a per-trip cost) differs from their action (changing features).

### 2. Truthful rules when people can only withhold
Anilesh K. Krishnaswamy, Haoming Li, David Rein, Hanrui Zhang, Vincent Conitzer. *Classification with Strategically
Withheld Data.* arXiv:2012.10203, 2020 (the arXiv page lists no venue; the AAAI 2021 version is at
<https://ojs.aaai.org/index.php/AAAI/article/view/16694>, which was not re-opened in this pass).
<https://arxiv.org/abs/2012.10203>

Agents can drop features but cannot invent them. The paper studies classifiers that give no incentive to drop, argues by the
revelation principle that these suffice, and proposes methods including a logistic regression with non-negative
coefficients (IC-LR).

**Used for:** the design goal of Part 2 (a rule under which withholding never helps) and the revelation-principle reading of
best-(k,v). Best-(k,v) is our own hand-built rule for sets of trips. It is **not** one of the paper's algorithms, and the
paper's optimality results do not carry over to it.

### 3. Followers who affect each other
Safwan Hossain, Evi Micha, Yiling Chen, Ariel Procaccia. *Strategic Classification With Externalities.* arXiv:2410.08032,
2024 (revised 2025). <https://arxiv.org/abs/2410.08032>

Agents' manipulations affect one another. Under the paper's assumptions the followers' simultaneous game is a potential game
with a unique pure Nash equilibrium.

**Used for:** the multiagent framing. Both of our pricing schemes make one driver's premium depend on the others. Their
uniqueness result relies on assumptions our rank-based ladder does not meet, and our solver found no pure equilibrium for
the plain threshold on the ladder.

### 4. Who moves first
Tijana Zrnic, Eric Mazumdar, S. Shankar Sastry, Michael I. Jordan. *Who Leads and Who Follows in Strategic Classification?*
arXiv:2106.12529, 2021. <https://arxiv.org/abs/2106.12529>

When both sides learn over time, the side that updates more slowly effectively leads.

**Used for:** framing the learning-driver experiment. We hold the insurer's rule fixed while drivers learn, which keeps the
insurer in the leader role. We did not test a faster-updating insurer.

### 5. Voluntary monitoring in auto insurance (empirical anchor)
Yizhou Jin, Shoshana Vasserman. *Buying Data from Consumers: The Impact of Monitoring in U.S. Auto Insurance.* NBER Working
Paper 29096, 2021, revised 2026. <https://www.nber.org/papers/w29096>

Per the abstract: safer drivers self-select into voluntary monitoring, monitored drivers become safer, and large discounts
are needed to induce take-up.

**Used for:** motivation that drivers choose what an insurer gets to see, and for including a simple participation check.
Their setting is opting into a programme, not withholding single trips, and none of their estimates are used.

### 6. Strategic under-reporting in a bonus-malus system (related work)
Zongxia Liang, Jiayu Zhang, Zhou Zhou, Bin Zou. *Optimal Underreporting and Competitive Equilibrium.* arXiv:2601.12655,
2026. <https://arxiv.org/abs/2601.12655>

Two insurers lead by setting bonus-malus premiums; insureds follow by choosing which losses to report; the insurers play a
Nash game on top.

**Used for:** positioning. It is a close insurance example of strategic under-reporting with Stackelberg order, but it
concerns claims, not telematics trips. Competing insurers are left as future work here.

## Further sources used to frame the baseline report

### 7. Leader and follower
Heinrich von Stackelberg. *Market Structure and Equilibrium.* Springer, 2011. <https://doi.org/10.1007/978-3-642-12586-7>

**Used for:** naming the order of moves (insurer commits first, drivers respond). Cited as the origin of the concept; the
text was not read.

### 8. Stackelberg games in adversarial prediction
Michael Brückner, Tobias Scheffer. *Stackelberg Games for Adversarial Prediction Problems.* KDD 2011.
<https://doi.org/10.1145/2020408.2020495>

The learner leads and the data generator follows, with spam filtering as the main example.

**Used for:** showing that the leader and follower structure has been applied to prediction problems before.

### 9. Multiagent framing
Yoav Shoham, Kevin Leyton-Brown. *Multiagent Systems: Algorithmic, Game-Theoretic, and Logical Foundations.* Cambridge
University Press, 2008. <https://doi.org/10.1017/CBO9780511811654>

**Used for:** general reference for treating each driver as an agent with a private objective.

### 10. Restricting attention to incentive-compatible mechanisms
Roger B. Myerson. *Incentive Compatibility and the Bargaining Problem.* Econometrica 47(1), 1979.
<https://doi.org/10.2307/1912346>

The abstract states that allocations reachable by any mechanism's equilibria are covered by incentive-compatible ones.
It does not use the words "revelation principle".

**Used for:** the revelation-principle motivation for designing a rule under which submitting everything is a best response.

### 11. Partial verifiability
Jerry R. Green, Jean-Jacques Laffont. *Partially Verifiable Information and Mechanism Design.* Review of Economic Studies
53(3), 1986. <https://doi.org/10.2307/2297639>

**Used for:** the caution that when only some claims can be verified, the revelation principle needs conditions.

### 12. Withheld information as bad news
Paul R. Milgrom. *Good News and Bad News: Representation Theorems and Applications.* Bell Journal of Economics 12(2),
1981. <https://doi.org/10.2307/3003562>

**Used for:** one related-work sentence on voluntary disclosure. The experiment does not rely on it.

### 13. Rules of persuasion with limited checking
Jacob Glazer, Ariel Rubinstein. *On Optimal Rules of Persuasion.* Econometrica 72(6), 2004.
<https://doi.org/10.1111/j.1468-0262.2004.00551.x>

A listener can check only part of a speaker's case; the paper studies which acceptance rules work best.

**Used for:** related work on designing rules under partial verification.

### 14. Hunger for bonus
Jean Lemaire. *La soif du bonus.* ASTIN Bulletin 9(1-2), 1977. <https://doi.org/10.1017/S051503610001148X>

Insured drivers pay small claims themselves to protect their bonus.

**Used for:** the classical insurance example of strategic under-reporting.

### 15. Bonus-malus systems
Jean Lemaire. *Bonus-Malus Systems: The European and Asian Approach to Merit-Rating.* North American Actuarial Journal
2(1), 1998. <https://doi.org/10.1080/10920277.1998.10595668>

Policyholders move between premium classes according to claim history.

**Used for:** stating how our one-period pricing differs from a classical bonus-malus system.

### 16. Drivers switching tracking off
J. Qi, M. Woolway, M. Kyropoulou, P. Kanellopoulos, D. Steele. *Telematics in Insurance: Challenges and Limitations.*
IEEE Access 13, 2025. <https://doi.org/10.1109/ACCESS.2025.3600095>

**Used for:** motivation that gaps in GPS data may come from drivers hiding risky driving.

### 17. A commercial relabelling feature
GEICO. *DriveEasy help center.* <https://www.geico.com/driveeasy/help-center/> (accessed 2026-12-04)

**Used for:** motivation that a user can relabel a trip as a passenger trip, which then does not count in the score. It is
a company help page, not research.

## What was not established

No source read here studies drivers withholding individual telematics trips. That comes from a short search, not a
systematic review, so it should not be reported as proof of novelty. Of the standard results on voluntary disclosure
("unravelling") only Milgrom's abstract was read, and the experiment does not rely on it. Security games were raised in
planning but were not read for this work and are not used.
