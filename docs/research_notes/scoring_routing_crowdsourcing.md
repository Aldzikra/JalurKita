# Sidewalk Accessibility Scoring, Accessible Routing, and Crowdsourced/CV Urban Accessibility Data

## How do studies compute accessibility scores per segment?

### Takeaway
Most segment scores combine counts of labeled barriers and features, weighted by type and severity, into a bounded value. Project Sidewalk's AccessScore puts a weighted sum through a sigmoid, and neighborhood scores are length-weighted averages of segment scores. Routing systems (AccessMap, MobiliSIG, Li et al. 2025) instead turn attributes (incline, curb ramps, length, barrier passability) into edge costs that change with the user's profile. Recent work shows that a barrier's severity depends on the mobility aid, so a single universal score is not enough.

### Cited Findings
- **AccessScore (Li, Orii, Saugstad, Froehlich, Mooney, Eisenberg, Labbé, Hammel; UW/UIC; workshop paper, arXiv 2211.11545, ~2022), "A Pilot Study of Sidewalk Equity in Seattle Using Crowdsourced Sidewalk Assessment Data":**
  - Labels (curb ramp, missing curb ramp, obstacle, surface problem, no sidewalk; severity 1–5) are joined to the nearest sidewalk segment within 30 ft and counted by type and severity into a feature vector.
  - Weights run from 0.2 to 1, mapped from severity. Positive features such as curb ramps get positive weights and barriers get negative weights.
  - Formula: AS_segment = 1/(1+e^-(w·x)).
  - Formula: AS_neighborhood = Σ AS_segment × (segment length / total length) per block group.
  - The paper does not fully specify the severity-to-weight mapping, and its worked example is internally inconsistent.
  - Data: 7,179 users, 1,196 miles, 211,350 raw labels → 157,559 after cleaning → 93,201 clusters used. Validation agreement was 76.1%.
  - Mean segment score was 0.49 and mean neighborhood score 0.47, with a radial pattern: higher in the urban core, lower in sprawl-era north Seattle.
  - The paper contradicts itself on the direction of the race correlation. Table 2 is the more reliable reference.
  - [arXiv 2211.11545](https://arxiv.org/pdf/2211.11545)
- **Li, Eisenberg, Pang, Hosseini, Labbé, Froehlich (2025, arXiv 2502.19888), "Accessibility for Whom? Perceptions of Sidewalk Barriers Across Disability Groups and Implications for Designing Personalized Maps":**
  - Method: online image survey with 144 participants and 190 responses across 5 mobility aids (cane, walker, scooter, manual and motorized wheelchair), rating the passability of 52 Project Sidewalk images.
  - Scooter users judged 46% of images impassable. Cane users were the most tolerant.
  - Groups agreed on low- and high-severity barriers but diverged on mid-severity surface problems.
  - Missing curb ramps were ranked hardest overall. Cane users ranked steep slopes first.
  - The authors propose weighting segment distances by each group's passability confidence, giving per-group maps and routes. In their prototype, the motorized-wheelchair route was longer but avoided missing ramps.
  - Excludes blind and low-vision users.
  - [arXiv 2502.19888](https://arxiv.org/pdf/2502.19888)
- **Bolten, Amini, Hao, Ravichandran, Stephens, Caspi (UW Taskar Center; arXiv 1602.04281, 2015/16), "Urban sidewalks: visualization and routing for individuals with limited mobility"** (the AccessMap precursor):
  - Method: weighted multi-attribute edge cost (incline from the National Elevation Dataset, curb ramps at crossings, construction permits) implemented as a custom SQL cost function in pgRouting. User-set weights let a wheelchair user penalize rampless crossings heavily, while a crutch user prioritizes distance.
  - Data: Seattle DOT sidewalks, King County Metro streets, and data.seattle.gov permits.
  - [ar5iv 1602.04281](https://ar5iv.arxiv.org/html/1602.04281)
- **Naghdizadegan Jahromi, Neysani Samany, Argany, Mostafavi (Heliyon, Jan 2025), "Enhancing sidewalk accessibility assessment for wheelchair users: An adaptive weighting fuzzy-based approach":**
  - Method: adaptive-weight fuzzy accessibility index in the MobiliSIG personalized routing tool, tested in Quebec City.
  - Segment length (fatigue) has a significant effect on the index. The approach is reported to be more realistic than the conventional fuzzy model.
  - The abstract gives no formula.
  - [DOAJ](https://doaj.org/article/10f01c5fa539444ca58a2d9bf9b24130)

### Inferences
- A practical scoring design has two parts: (a) a severity-weighted, length-normalized segment score for city dashboards and equity analysis, and (b) profile-specific edge costs (by aid type, user-adjustable) for routing. The Li 2025 passability data offer empirical priors for those weights.
- Sigmoid-of-counts scores do not normalize by segment length at the segment level, so long segments collect more labels. This is a design choice a new service should revisit.

### Gaps
- I found no published, validated, standard severity-to-weight mapping. Weights are researcher-set.
- I found few studies that validate scores against measured travel outcomes (for example, GPS traces of wheelchair users).
- Walkability indices such as Walk Score and GIS-based indices were not covered in depth in this pass.

## What evidence shows crowdsourced + CV data is reliable and used by cities?

### Takeaway
Crowdsourced remote auditing gives moderate accuracy: good for curb ramps, poor for obstacles and surface problems. Accuracy rises with multiple labelers and validation. CV is now very strong for curb-ramp detection (AP of about 0.92) but weak on fine-grained severity attributes. Cities engage through deployments, interviews, and AccessMap rollouts. The documented evidence of cities actually changing capital or maintenance decisions because of this data is thin.

### Cited Findings
**Crowdsourcing reliability**
- **Saha, Saugstad, Maddali, Zeng, Holland, Bower, Dash, Chen, Li, Hara, Froehlich (CHI 2019), "Project Sidewalk: A Web-based Crowdsourcing Tool for Collecting Sidewalk Accessibility Data at Scale":**
  - Deployment: 18 months in Washington DC with 797 users (627 volunteers, 170 MTurk workers), 205,385 labels, and 2,941 miles audited (all 1,075 miles of DC streets were covered).
  - Overall raw accuracy was 71.7%, with about 63% recall at about 71% precision.

    | Label type | Recall | Precision |
    |---|---|---|
    | Curb ramp | 86.0% | 95.4% |
    | No curb ramp | 69.3% | 20.5% |
    | Obstacle | 39.9% | 47.5% |
    | Surface problem | 27.1% | 72.6% |

  - High-severity problems had higher recall: 83.3% vs 57.0% for low-severity ones.
  - Five labelers per street raised recall to 91.7% but cut precision to 55.0%. Majority vote gave 87.4% precision at 59.5% recall.
  - Paid workers had higher recall (67.8%) than registered (61.4%) and anonymous (48.8%) volunteers. Precision was similar across groups.
  - Contributions followed a power law.
  - Common errors: driveways labeled as curb ramps.
  - Cost estimate: about $34k and 8 days to audit DC with 100 paid workers.
  - Stakeholder interviews (n=14, including 6 government officials): officials saw the data as a way to triage field inspections and wanted export and integration with their 311 service-request system. Concerns were outdated imagery and reliability.
  - Over a dozen US and Canadian cities contacted the team.
  - [CHI 2019 PDF](https://makeabilitylab.cs.washington.edu/media/publications/Saha_ProjectSidewalkAWebBasedCrowdsourcingToolForCollectingSidewalkAccessibilityDataAtScale_CHI2019.pdf)
- **Mobasheri, Sun, Loos, Ali (Sustainability 9(6):997, 2017), "Are crowdsourced datasets suitable for specialized routing services? Case study of OpenStreetMap for routing of people with limited mobility":** found that sidewalk and accessibility attributes in OSM are incomplete. The citing paper also notes that Wheelmap's free re-tagging raises data-integrity concerns, but it does not formally assess Wheelmap's quality. — [MDPI](https://www.mdpi.com/2071-1050/9/6/997); [Geospatial Info Sci. article](https://link.springer.com/article/10.1186/s40965-017-0040-5)

**CV reliability**
- **Hara et al. (UIST 2014), "Tohme":** combined crowdsourcing, CV, and machine learning to detect curb ramps in Google Street View. This is the foundational crowd+CV hybrid. — [PDF](https://makeabilitylab.cs.washington.edu/media/publications/Hara_TohmeDetectingCurbRampsInGoogleStreetViewUsingCrowdsourcingComputerVisionAndMachineLearning_UIST2014.pdf)
- **Hosseini, Saugstad, Miranda, Sevtsuk, Silva, Froehlich (arXiv 2206.13677, ~2022), "Towards Global-Scale Crowd+AI Techniques to Map and Assess Sidewalks for People with Disabilities":**
  - Aerial sidewalk segmentation (HRNet+OCR) reached mIoU 84.5%, and 82.7% for sidewalks.
  - Polygon overlap with city GIS was 98.9% in Cambridge, 98.3% in NYC, and 84.4% in DC.
  - Surface-material segmentation (CitySurfaces) reached mIoU 88.4%.
  - A ResNet-18 label validator (Weld et al.) reached 81.3% precision and 77.2% recall.
  - Totals: over 700k labels and 400k validations across Project Sidewalk deployments.
  - [arXiv 2206.13677](https://arxiv.org/pdf/2206.13677)
- **Liu, Wu, Rapo, Kulkarni, Freiburger, Saugstad, Li, Froehlich, Hosseini (ASSETS 2024), "Towards Fine-Grained Sidewalk Accessibility Assessment with Deep Learning: Initial Benchmarks and an Open Dataset":**
  - Classifies 33 fine-grained tags with DINOv2 and CLIP.
  - Only 13 of 33 tags reached weighted F1 ≥ 0.7. Examples: missing tactile warning 0.94, parked car 0.93, steep curb ramp 0.
  - The clean 24k dataset beat the noisy 87k crowd dataset; for example, curb-ramp F1 was 0.62 vs 0.30. The authors conclude that "more training data alone is not better."
  - Severity is not inferred. Errors come from shadows, occlusion, and interclass similarity.
  - [ASSETS 2024 PDF](https://makeabilitylab.cs.washington.edu/media/publications/Liu_TowardsFineGrainedSidewalkAccessibilityAssessmentWithDeepLearningInitialBenchmarksAndAnOpenDataset_ASSETS2024.pdf)
- **O'Meara, Hwang, Wang, Saugstad, Froehlich (arXiv 2508.09415, Aug 2025), "RampNet":**
  - Auto-labels Google Street View panoramas from open government curb-ramp coordinates (NYC, Portland, Bend), producing 214,376 panoramas and 849,895 labels.
  - Auto-labels scored 92.5% recall and 94.0% precision against manual ground truth.
  - The ConvNeXt V2 detector reached AP 0.924, vs 0.380 for the prior state of the art.
  - Government open data used as weak supervision is a scalable strategy.
  - [arXiv 2508.09415](https://arxiv.org/html/2508.09415v1)

**Sensor-based (smartphone/wheelchair) collection**
- **Watanabe, Takahashi, Sato, Iwasawa, Matsuo, Yairi (arXiv 2101.03724, ~2020/21):**
  - Setup: iPod-touch accelerometer under the wheelchair seat (50 Hz) plus QZSS positioning. Nine wheelchair users drove a 1.4 km route in Tokyo (about 7.5 h of data).
  - A CNN classified slope, curb, and tactile indicators with 86.4% accuracy and macro-F 71.3.
  - ConvVAE reconstruction error flagged curbs and construction without labels.
  - [arXiv 2101.03724](https://arxiv.org/pdf/2101.03724)

**City use and deployments**
- Project Sidewalk lists 47 deployment cities in 10 countries: 35 in the US, plus São Paulo, Mexico City, Amsterdam, Santiago, Chandigarh, Auckland, and others. Funders include NSF, Google, Sloan, PacTrans, and CREATE. City-level partners are not named on the page. — [Project Sidewalk Cities](https://sidewalk-detroit.cs.washington.edu/cities)
- AccessMap (UW Taskar Center, Caspi/Bolten) launched in 2017 and had received over 35,000 routing requests by Nov 2020. It is available in Seattle, Bellingham, and Mount Vernon, WA. Data collection was underway in Austin and San Jose. — [UW Urban news, 2020](https://urban.uw.edu/news/accessible-pedestrian-routing-tools-expand-to-three-washington-cities)
- A mobile AccessMap app for Android and iOS launched in Dec 2021. — [UW CSE news](https://news.cs.washington.edu/2021/12/03/taskar-center-launches-first-mobile-version-of-accessmap-pedestrian-trip-planning-tool-for-android-and-ios/)
- OpenSidewalks: an OSM-inspired, in-development schema for routable pedestrian networks with attributes such as width, surface, steepness, and shared traffic. It is collected through mapathons and school teams and is linked to the Annotations for Pedestrian Environment (APE) dataset and TDEI. — [TCAT OpenSidewalks](https://tcat.cs.washington.edu/opensidewalks/); [Schema GitHub](https://github.com/OpenSidewalks/OpenSidewalks-Schema)
- TDEI is a US DOT ITS4US-funded UW Transportation Data Exchange Initiative, listed on data.gov. — [data.gov](https://catalog.data.gov/dataset/its4us-uw-transportation-data-exchange-initiative-tdei) (not fetched in detail)

**Privacy in street imagery**
- **Frome et al. (ICCV 2009), "Large-scale Privacy Protection in Google Street View":** a high-recall sliding-window detector plus post-processing blurs more than 89% of faces and 94–96% of license plates. — [Google Research](https://research.google/pubs/large-scale-privacy-protection-in-google-street-view/)
- **Mapillary (2018 blog post):** semantic-segmentation blurring trained on 1.74M community-edited blurs and 27k Vistas images. Mapillary claims 99.9% of identifiable faces and plates are detected, with 0.078% of pixels wrongly blurred. These are vendor claims, not peer-reviewed. — [Mapillary blog](https://blog.mapillary.com/update/2018/04/19/accurate-privacy-blurring-at-scale.html)

### Inferences
- Reliability depends heavily on the label type. A service should combine crowd input, model pre-detection, and multi-validator consensus, and should show per-label confidence.
- City adoption in the literature rests mainly on stated interest (interviews, deployments) rather than on documented decisions. Integration with 311/work-order systems is what officials asked for.
- Privacy detection recall has risen from about 89% (2009) to a claimed 99.9% (2018). New first-party imagery (smartphone or dashcam) still needs its own blurring pipeline, because Street View and Mapillary blur only their own imagery.

### Gaps
- I found no peer-reviewed study of a dashcam-based sidewalk accessibility audit. This pass found only smartphone or wheelchair accelerometer work.
- I found no formal quantitative quality assessment of Wheelmap's accuracy.
- I found no documented case of a city budgeting or repairing based on Project Sidewalk or AccessMap data. Only interviews and partnerships were found.
- I found no studies from Indonesia or Southeast Asia.

## What are gaps a new service could address?

### Takeaway
The open problems are well documented:
- stale or outdated imagery
- inferring severity, not just presence
- fine-grained attributes (width, slope, landing space)
- personalization beyond wheelchair users
- missing data in cities with no official GIS (for example, DC lacked sidewalk data)
- the link from data to city workflows
- privacy for self-collected imagery

### Cited Findings
- Stakeholders worried about outdated GSV imagery and data reliability. — [Saha CHI 2019](https://makeabilitylab.cs.washington.edu/media/publications/Saha_ProjectSidewalkAWebBasedCrowdsourcingToolForCollectingSidewalkAccessibilityDataAtScale_CHI2019.pdf)
- Labels lack creation dates, so they can be mismatched in time with imagery. About 5.6% of Seattle sidewalks remained unaudited. — [arXiv 2211.11545](https://arxiv.org/pdf/2211.11545)
- CV does not infer severity. "Steep" curb ramp scored F1 = 0, and "not enough landing space" 0.20. — [Liu ASSETS 2024](https://makeabilitylab.cs.washington.edu/media/publications/Liu_TowardsFineGrainedSidewalkAccessibilityAssessmentWithDeepLearningInitialBenchmarksAndAnOpenDataset_ASSETS2024.pdf)
- Personalized maps still exclude blind and low-vision users and need topography and width data. — [arXiv 2502.19888](https://arxiv.org/pdf/2502.19888)
- OSM accessibility attributes are incomplete. — [Mobasheri 2017](https://www.mdpi.com/2071-1050/9/6/997)
- DC had no official pedestrian network, and CV aerial extraction filled the gap. — [arXiv 2206.13677](https://arxiv.org/pdf/2206.13677)
- Officials want export, visualization, and integration with service requests. — [Saha CHI 2019](https://makeabilitylab.cs.washington.edu/media/publications/Saha_ProjectSidewalkAWebBasedCrowdsourcingToolForCollectingSidewalkAccessibilityDataAtScale_CHI2019.pdf)

### Inferences
Opportunities for a new service, for example in Indonesian cities with sparse GSV and GIS coverage:
1. Fresh first-party smartphone or dashcam capture, with on-device face and plate blurring, to address imagery staleness.
2. CV pre-labeling plus crowd validation, keeping each label's timestamp.
3. Severity- and length-aware segment scores, published openly in an OpenSidewalks/OSM-compatible schema.
4. Aid-specific routing profiles based on the Li 2025 passability data.
5. Accelerometer crowdsensing for surface roughness and slope.
6. A city dashboard that turns detected problems into work orders and tracks repairs.

### Gaps
- I found no evidence of how well GSV/Mapillary coverage or CV models transfer to Global South sidewalks (informal vendors, motorbikes parked on sidewalks). This needs dedicated research.
- No cost or benefit evidence comparing a CV audit to manual field audits from the city's perspective was found, beyond Saha's $34k estimate.
