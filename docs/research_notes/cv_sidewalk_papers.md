# Computer Vision for Automated Sidewalk Accessibility Assessment: Key Papers

## What are the seminal and most recent (2020–2026) papers?

### Takeaway
The field grew out of the Makeability Lab line of work (Hara/Froehlich at UMD, then UW). It ran from crowdsourcing on Google Street View (GSV) in 2012–13, to CV-plus-crowd curb ramp detection (Tohme, UIST 2014), to Project Sidewalk (CHI 2019), to deep learning (Weld, ASSETS 2019). Work since 2023 has three main strands: aerial sidewalk network extraction (Tile2Net), foundation-model tagging (DINOv2/CLIP, ASSETS 2024) with AI-assisted crowd QA (LabelAId, CHI 2024), and geometric width estimation (OASIS, UrbanVGGT).

### Cited Findings
**Seminal (2012–2019)**
- Hara, Le, Froehlich, "A Feasibility Study of Crowdsourcing and Google Street View to Determine Sidewalk Accessibility," ASSETS 2012 (poster/short). This is the first feasibility study — [PDF](https://makeabilitylab.cs.washington.edu/media/publications/Hara_AFeasibilityStudyOfCrowdsourcingAndGoogleStreetViewToDetermineSidewalkAccessibility_ASSETS2012.pdf)
- Hara, Le, Froehlich, "Combining Crowdsourcing and Google Street View to Identify Street-level Accessibility Problems," CHI 2013. It produced 13,379 problem labels and 19,189 verification labels from 402 MTurk workers. Untrained workers detected whether a problem was present with 81% accuracy, rising to 93% with simple quality control — [UMIACS](https://umiacs.umd.edu/node/19215); [dblp](https://dblp.uni-trier.de/rec/conf/chi/HaraLF13.html)
- Hara et al., "An Initial Study of Automatic Curb Ramp Detection with Crowdsourced Verification Using Google Street View Images," HCOMP 2013 — [PDF](https://makeabilitylab.cs.washington.edu/media/publications/Hara_AnInitialStudyOfAutomaticCurbRampDetectionWithCrowdsourcedVerificationUsingGoogleStreetViewImages_HCOMP2013.pdf)
- Hara, Sun, Moore, Jacobs, Froehlich, "Tohme: Detecting Curb Ramps in Google Street View Using Crowdsourcing, Computer Vision, and Machine Learning," UIST 2014.
  - Method: a human labeling pipeline and a CV-detection-plus-human-verification pipeline, with an SVM controller that routes each scene based on predicted performance.
  - Data: 1,086 GSV intersection scenes from 4 North American cities and 403 crowd workers.
  - Results: F-measure 84% vs. 86% for manual labeling only, at 13% lower time cost.
  - The authors call it the first CV-based curb ramp detector — [Project page](https://makeabilitylab.cs.washington.edu/project/tohme); [PDF](https://makeabilitylab.cs.washington.edu/media/publications/Hara_TohmeDetectingCurbRampsInGoogleStreetViewUsingCrowdsourcingComputerVisionAndMachineLearning_UIST2014.pdf)
- A later review notes Tohme's limits: it covered only curb ramps and used a small training set — [Hosseini et al. 2022 arXiv](https://arxiv.org/pdf/2206.13677)
- Saha, Saugstad, Maddali, Zeng, Holland, Bower, Dash, Chen, Li, Hara, Froehlich, "Project Sidewalk: A Web-based Crowdsourcing Tool for Collecting Sidewalk Accessibility Data at Scale," CHI 2019. In the Washington DC deployment, about 1,400 users audited 2,934 km and produced about 250,000 labels — [PDF](https://makeabilitylab.cs.washington.edu/media/publications/Saha_ProjectSidewalkAWebBasedCrowdsourcingToolForCollectingSidewalkAccessibilityDataAtScale_CHI2019.pdf); figures from [Hosseini et al. 2022](https://arxiv.org/pdf/2206.13677)
- Weld, Jang, Li, Zeng, Heimerl, Froehlich, "Deep Learning for Automatically Detecting Sidewalk Accessibility Problems Using Streetscape Imagery," ASSETS 2019 (Best Student Paper).
  - Method: a ResNet modified to take image features plus non-image features (geography, position in the panorama), trained on 300k+ Project Sidewalk labels.
  - Tasks: validating crowd labels and labeling problems automatically. The paper also studies training-set size and cross-city generalization — [SIGACCESS](https://www.sigaccess.org/2019/11/2019-best-student-paper/)
  - Reported results, as summarized by Hosseini et al.: a ResNet-18 variant using LiDAR depth, scene position, and geography reached 81.3% precision and 77.2% recall on label validation. Pre-training on DC helped models for Seattle and Newberg, OR — [Hosseini et al. 2022](https://arxiv.org/pdf/2206.13677)
  - The award page says results "in some cases meet or exceed human labeling performance" — [SIGACCESS](https://www.sigaccess.org/2019/11/2019-best-student-paper/)

**Recent (2020–2026)**
- Hosseini, Saugstad, Miranda, Sevtsuk, Silva, Froehlich, "Towards Global-Scale Crowd+AI Techniques to Map and Assess Sidewalks for People with Disabilities," arXiv 2206.13677 (2022; workshop/position paper, venue not confirmed).
  - Four-stage pipeline: (1) HRNet-W48+OCR segmentation of aerial imagery into sidewalk, crosswalk, and road; (2) network topology from polygons and centerlines; (3) CitySurfaces material classification on GSV with active learning; (4) Crowd+AI accessibility labeling — [arXiv](https://arxiv.org/pdf/2206.13677)
  - Results: aerial segmentation mIoU 84.5% (sidewalk 82.7%, crosswalk 75.4%, road 86.0%). Polygon overlap with official GIS was 98.9% in Cambridge, 98.3% in NYC, and 84.4% in DC. Network segments matched OSM 83.1%, 85.1%, and 76.9% of the time respectively. Surface-material mIoU was 88.4% — [arXiv](https://arxiv.org/pdf/2206.13677)
- Tile2Net. Hosseini, Sevtsuk, Miranda, Cesar Jr., Silva, "Mapping the walk: A scalable computer vision approach for generating sidewalk network datasets from aerial imagery," Computers, Environment and Urban Systems (CEUS), 2023. Open-source code is at VIDA-NYU/tile2net — [EVL](https://www.evl.uic.edu/pubs/2703); [NSF PAR](https://par.nsf.gov/biblio/10493942); [GitHub](https://github.com/VIDA-NYU/tile2net)
  - The co-author list and journal are inferred from the EVL file name and listing. The NSF page could not be fetched to confirm the DOI.
- Li, Zhang, Kulkarni, Iyer, Saugstad, Huang, Althoff, Safranchik, Patel, Froehlich, "LabelAId: Just-in-time AI Interventions for Improving Human Labeling Quality and Domain Knowledge in Crowdsourcing Systems," CHI 2024 (venue from the PDF file name).
  - Method: programmatic weak supervision (Snorkel, 8 labeling functions), then an FT-Transformer fine-tuned on expert-validated labels.
  - Data: about 196k unannotated and about 25.9k expert-validated Project Sidewalk labels from Seattle, Chicago, and Oradell, NJ.
  - Results: with 50 fine-tuning labels, 73.3% accuracy and 83.6% precision, up to 36.7% better than baselines. In the 34-person user study, label precision rose 19.2% (p ≤ 0.01) with no significant change in labeling time — [arXiv 2403.09810](https://arxiv.org/html/2403.09810v1); [PDF](https://ubicomplab.cs.washington.edu/pdfs/Zhihan_LabelAId_CHI2024.pdf)
- Liu, Wu, Rapo, Kulkarni, Freiburger, Saugstad, Hosseini, Li, Froehlich, "Towards Fine-Grained Sidewalk Accessibility Assessment with Deep Learning: Initial Benchmarks and an Open Dataset," ASSETS 2024, DOI 10.1145/3663548.3688531.
  - Task: classify 33 fine-grained tags across 4 categories (curb ramp, crosswalk, obstacle, surface problem) from 640×640 crops.
  - Models: DINOv2 (ViT-B/14) vs. CLIP ViT-B/16. YOLOv8 underperformed and was dropped — [PDF](https://makeabilitylab.cs.washington.edu/media/publications/Liu_TowardsFineGrainedSidewalkAccessibilityAssessmentWithDeepLearningInitialBenchmarksAndAnOpenDataset_ASSETS2024.pdf)
- Zhang, Devalapalli, Mehta, Caspi (UW Taskar Center), "OASIS: Automated Assessment of Urban Pedestrian Paths at Scale," arXiv 2303.02287 (preprint, under review).
  - Hardware: ZED stereo camera, RTK GPS, and Jetson Nano.
  - Method: ESPNetv2-PED segmentation, then geolocation of objects and width estimation.
  - Pilot sites: Bellevue, Redmond, and Seattle — [arXiv](https://arxiv.org/pdf/2303.02287)
- Tan and Zhang, "UrbanVGGT: Scalable Sidewalk Width Estimation from Street View Images," arXiv 2603.22531 (2026). Apparently also an ISPRS Archives XLIX-B2-2026 paper; the match is not confirmed.
  - Method: SegFormer-B5, then VGGT 3D point map, a RANSAC ground-plane fit, and camera-height scale calibration at 2.5 m — [arXiv](https://arxiv.org/pdf/2603.22531); [ISPRS](https://isprs-archives.copernicus.org/articles/XLIX-B2-2026/559/2026/)
- Thoma, Theodosiou, Partaourides, Vassiliades, Michael, Lanitis, "PEDESTRIAN: An Egocentric Vision Dataset for Obstacle Detection on Pavements," arXiv 2512.19190 (Dec 2025). It has 340 smartphone videos from a pedestrian viewpoint covering 29 obstacle classes — [arXiv](https://arxiv.org/abs/2512.19190v1)
- Tactile paving: Hwang, Adhikari, Shodhaka, Kim (UMass Amherst), "Synthetic data augmentation for robotic mobility aids to support blind and low vision people," arXiv 2409.11164 (2024).
  - Introduces SToP (Synthetic Tactile-on-Paving), made with Unreal Engine 4 and NDDS, with boxes, masks, depth, and camera intrinsics.
  - YOLOv8 and YOLO-World were fine-tuned on 3,000 synthetic pairs and tested on real robot footage, but only qualitatively — [arXiv](https://arxiv.org/html/2409.11164v1)
  - Other tactile paving work exists in non-top venues (DergiPark journals) and on Roboflow but was not verified — [Roboflow](https://universe.roboflow.com/work-rdjfc/tactile_pavement)
- AccessMap and OpenSidewalks (UW Taskar Center; Bolten, Caspi): an accessible pedestrian routing tool and an open sidewalk data schema. Most sources found are news pages, theses, and webinars rather than CV papers — [UW news](https://urbanalytics.uw.edu/news/2020/11/10/open-sidewalks); [Bolten thesis](https://digital.lib.washington.edu/researchworks/items/63c791bd-8aa9-436c-864f-185b290a3a64/full); [USDOT webinar](https://its.dot.gov/its4us/pdf/USDOT_ITS4US_UW_Webinar.pdf); [arXiv 1602.04281](https://www.arxiv.org/pdf/1602.04281)

### Inferences
- The research path runs from crowd labeling, to CV-assisted crowd labeling, to deep learning trained on crowd labels, to foundation models plus AI-guided crowd QA. Throughout, Project Sidewalk serves as the main source of training data.
- 2024–2026 work shows a shift toward geometric attributes such as width, measured with 3D foundation models (VGGT) rather than only by detection.

### Gaps
- I could not confirm the Tile2Net DOI or its exact metrics from the primary page (NSF PAR fetch failed). The metrics above come from the closely related Hosseini et al. 2022 arXiv paper.
- I did not retrieve a peer-reviewed CV paper on AccessMap or OpenSidewalks. These are mostly data-standard and routing projects.
- I did not deeply verify sidewalk-specific surface damage papers. NC A&T has a "concrete sidewalk deficiency detection and mapping" series ([profile](https://profiles.ncat.edu/en/publications/automatic-concrete-sidewalk-deficiency-detection-and-mapping-with-5/)), but its details were not fetched.
- I did not retrieve the original Weld 2019 metrics from the paper itself. The numbers above are secondary.
- I did not search other Project Sidewalk follow-ups such as Saha's ASSETS work on stakeholder perceptions, Li et al. on Project Sidewalk deployments in other cities, or the 2023–25 "Sidewalk Gallery" or LLM labeling papers.

## Which datasets exist (labels, size, license)?

### Takeaway
Project Sidewalk is the dominant labeled resource. It covers curb ramps, missing curb ramps, obstacles, surface problems, and missing sidewalks on GSV, with more than 700k labels across more than 10 cities as of 2022. The ASSETS 2024 tag dataset is its main open CV benchmark. Other datasets are small or narrow: synthetic tactile paving (SToP), egocentric obstacle video (PEDESTRIAN), and asphalt cracks (SUT-Crack). License information is mostly missing.

### Cited Findings
- **Project Sidewalk:** the 2018 DC pilot produced about 250k labels from 2,934 km. By 2022, deployments in 10 more cities (including in Mexico and the Netherlands) had produced over 700k labels and 400k validations. Label types are curb ramp, missing curb ramp, obstacle, surface problem, and no sidewalk — [Hosseini et al. 2022](https://arxiv.org/pdf/2206.13677)
- **The Weld 2019 training corpus** used 300k+ image labels — [SIGACCESS](https://www.sigaccess.org/2019/11/2019-best-student-paper/)
- **ASSETS 2024 fine-grained tag dataset** — [Liu et al. 2024](https://makeabilitylab.cs.washington.edu/media/publications/Liu_TowardsFineGrainedSidewalkAccessibilityAssessmentWithDeepLearningInitialBenchmarksAndAnOpenDataset_ASSETS2024.pdf)
  - Dataset 1 (cleaned): 24,009 labels and 29,311 tags from 10 cities.
  - Dataset 2 (raw): 87,495 labels and 66,875 tags from 12 cities.
  - Shared test set: 4,793 labels and 5,325 tags.
  - 33 tags. Code and data are at github.com/ProjectSidewalk/sidewalk-tagger-ai. The license is not stated in the paper.
- **Tohme dataset:** 1,086 GSV intersection scenes from 4 cities — [Project page](https://makeabilitylab.cs.washington.edu/project/tohme)
- **CHI 2013 dataset:** 13,379 labels and 19,189 verifications — [UMIACS](https://umiacs.umd.edu/node/19215)
- **Tile2Net / Hosseini training data:** open government planimetrics from Cambridge MA, DC, and NYC, with about 12,000 training tiles (2,500 manually corrected), plus a 73k-tile DC demo. CitySurfaces used 3,226 street-level images from Boston and Manhattan — [Hosseini et al. 2022](https://arxiv.org/pdf/2206.13677). Tile2Net code is open — [GitHub](https://github.com/VIDA-NYU/tile2net)
- **LabelAId corpus:** about 196k unannotated and about 25.9k expert-validated Project Sidewalk labels — [arXiv](https://arxiv.org/html/2403.09810v1)
- **UrbanVGGT** — [arXiv](https://arxiv.org/pdf/2603.22531)
  - DC width benchmark: about 300 GSV images at 640×640, with ground-truth widths of 0.56–3.94 m.
  - SV-SideWidth prototype: 1,931 measurements across 527 OSM segments in NYC, São Paulo, and Nairobi. It has not been validated.
- **PEDESTRIAN:** 340 egocentric videos with 29 obstacle classes. The license is not stated in the abstract — [arXiv](https://arxiv.org/abs/2512.19190v1)
- **SToP (synthetic tactile paving):** includes boxes, masks, depth, and intrinsics, and is publicly released — [arXiv](https://arxiv.org/html/2409.11164v1)
- **SUT-Crack (Sabouri and Sepidbar, Data in Brief vol. 51, 109642, Dec 2023):** 130 asphalt pavement images with pixel ground truth and over 25k 200×200 patches. It covers road pavement, not sidewalks — [DOAJ](https://doaj.org/article/9c59149093bd4abdb8093668ee30c8b6)

### Inferences
- No large, openly licensed, pixel-level sidewalk damage dataset turned up. Crack datasets mostly cover road asphalt, so sidewalk damage work would likely have to adapt them.

### Gaps
- Licenses for the Project Sidewalk API data, the ASSETS 2024 dataset, PEDESTRIAN, and SToP were not confirmed.
- I found no peer-reviewed real-world tactile paving benchmark with metrics.

## What accuracy/metrics were reached, and what are open gaps?

### Takeaway
Aerial sidewalk segmentation is mature, at about 83% sidewalk IoU and 84–99% agreement with official GIS. Binary label validation sits around 80% precision and recall. Fine-grained condition tagging is uneven, with only 13 of 33 tags reaching F1 ≥ 0.7. Width estimation reaches about 0.18 m RMSE with stereo or LiDAR rigs and about 0.25 m MAE from single GSV images. Cross-city generalization, noisy labels, long-tail classes, severity prediction, and benchmarks remain open.

### Cited Findings
- **Tohme:** F 84% vs. 86% for humans, at 13% lower time cost — [Project page](https://makeabilitylab.cs.washington.edu/project/tohme)
- **Weld 2019:** 81.3% precision and 77.2% recall on label validation, per a secondary summary — [Hosseini 2022](https://arxiv.org/pdf/2206.13677)
- **Aerial segmentation and network:** results as listed in the first section — [Hosseini 2022](https://arxiv.org/pdf/2206.13677)
  - Segmentation mIoU 84.5%, sidewalk IoU 82.7%.
  - Polygon overlap with official GIS: 84.4–98.9%.
  - Network match with OSM: 76.9–85.1%.
  - Surface materials mIoU 88.4%.
- **ASSETS 2024 tagging (DINOv2 vs. CLIP)** — [Liu 2024](https://makeabilitylab.cs.washington.edu/media/publications/Liu_TowardsFineGrainedSidewalkAccessibilityAssessmentWithDeepLearningInitialBenchmarksAndAnOpenDataset_ASSETS2024.pdf)
  - Obstacles: mAP 0.71 vs. 0.68 and weighted F1 0.73 vs. 0.70. Crosswalk macro-F1: 0.60 vs. 0.48.
  - Best tags (F1): missing tactile warning 0.94, parked car 0.93, brick/cobblestone 0.91.
  - Failed tags: "steep" and "utility panel" both scored F1 0, and "narrow" obstacles scored 0.30.
  - Training on raw, noisy data hurt results: curb ramp weighted F1 fell from 0.62 to 0.30 and crosswalk from 0.68 to 0.36. Conclusion: cleaner data beats more data.
  - Error sources: shadows, overexposure, occlusion, and distant features. Severity was not predicted.
- **LabelAId:** results as listed in the first section — [arXiv](https://arxiv.org/html/2403.09810v1)
  - 73.3% accuracy and 83.6% precision with 50 labels.
  - Fine-tuning for a specific city raised Oradell accuracy from 80.8% to 91.4%.
  - In an unseen city (Newberg), 78.3% accuracy.
- **OASIS:** width mean error 0.18 m (RMSE 0.11–0.29 m by city). Segmentation IoU 0.607 vs. 0.547 for the baseline. Sidewalk network precision 0.94, recall 0.98, F1 0.96 — [arXiv](https://arxiv.org/pdf/2303.02287)
- **UrbanVGGT** — [arXiv](https://arxiv.org/pdf/2603.22531)
  - MAE 0.252 m and RMSE 0.293 m. 49.9% of estimates fall within 0.25 m and 95.5% within 0.50 m.
  - Without scale calibration, MAE rises to 1.571 m.
  - Best baseline: UniDepthV2 at 0.289 m. The margin is modest, and only DC was validated.
- **SToP tactile paving:** results are qualitative only, with no metrics. Extreme lighting and occlusion are open challenges — [arXiv](https://arxiv.org/html/2409.11164v1)
- **Open challenges named by Hosseini et al.:** how crowds and AI should divide the work, generalization across urban forms, bias and failure cases, label reliability, defining accessibility scores, and the need for a shared benchmark of satellite and streetscape scenes — [arXiv](https://arxiv.org/pdf/2206.13677)

### Inferences
- Metrics are not comparable across studies, which use F-measure, precision/recall, mIoU, and width MAE on different cities and datasets. The lack of a standard benchmark is itself a key gap.
- Several categories remain hard for image-only models: slope ("steep"), narrowness, and severity. These suggest a need for depth, 3D, or LiDAR fusion, building on Weld's depth features and the VGGT approach.
- Nearly all validation is in US cities, with a few in Europe and Mexico. Transfer to the Global South (e.g., Indonesia) is largely untested. UrbanVGGT's Nairobi and São Paulo data is unvalidated.

### Gaps
- No verified metrics for sidewalk-specific surface damage detection, as opposed to road cracks.
- No verified peer-reviewed tactile paving detection metrics on real imagery.
- No primary-source verification of the Tile2Net CEUS paper's own metrics.
