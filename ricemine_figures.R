#!/usr/bin/env Rscript
# RiceMine paper figures — Nature-family journal quality
# Figure 2: Backbone parent × Stress literature matrix (ComplexHeatmap)
# Figure 3: FSM Gate comparison across paper types

library(ComplexHeatmap)
library(circlize)
library(ggplot2)
library(patchwork)
library(dplyr)
library(svglite)

OUT <- "D:/project/AutoResearch-rice-T2T/paper_rewriting_output/figures"
dir.create(OUT, showWarnings=FALSE, recursive=TRUE)

# ── Data ──
varieties <- c("Nipponbare","IR64","Kasalath","AZUCENA","Koshihikari","9311",
               "MH63","ZS97","Teqing","Lemont","N22","NONA_BOKRA","ZH11","NJ",
               "KYG","ARC","CMeo","Fujisaka5","LIMA")
stresses <- c("Cold","Drought","Heat","Salt","Submergence","Disease","Heavy Metal")

coverage <- matrix(c(
  66,91,73,92,40,120,100,  # Nipponbare
  60,95,59,72,57,85,75,    # IR64
  25,34,25,38,21,46,40,    # Kasalath
  20,44,23,28,22,37,25,    # AZUCENA
  29,23,23,35,18,33,34,    # Koshihikari
  21,30,15,26,13,50,37,    # 9311
  19,25,17,27,17,37,33,    # MH63
  11,28,18,20,11,26,29,    # ZS97
  14,25,15,22,15,22,17,    # Teqing
  11,19,14,17,12,22,15,    # Lemont
  14,18,16,17,13,10,12,    # N22
  12,18,11,21,11,10,9,     # NONA_BOKRA
  5,9,2,9,2,4,6,           # ZH11
  2,6,5,3,1,5,3,           # NJ
  0,1,1,1,1,1,1,           # KYG
  0,1,1,1,1,1,1,           # ARC
  0,1,1,1,1,1,1,           # CMeo
  2,1,0,1,1,2,2,           # Fujisaka5
  0,1,1,1,1,1,1            # LIMA
), nrow=19, byrow=TRUE)
colnames(coverage) <- stresses
rownames(coverage) <- varieties

# ── Figure 2: ComplexHeatmap ──
# Color scale: white (0 papers) → teal (mid) → dark red (high)
col_fun <- colorRamp2(c(0, 20, 60, 120), c("#f7f7f7","#91bfdb","#4575b4","#d73027"))

# Row annotation: T2T genome availability
t2t_status <- c(rep("T2T available",14), rep("No T2T",3), rep("T2T available",2))
names(t2t_status) <- varieties
row_ha <- rowAnnotation(
  T2T = t2t_status,
  col = list(T2T = c("T2T available"="#2E86AB", "No T2T"="#C73E1D")),
  gp = gpar(col="white"),
  annotation_legend_param = list(title="Genome")
)

# Column annotation: total papers per stress
col_totals <- colSums(coverage)
col_ha <- HeatmapAnnotation(
  Total = anno_barplot(col_totals, gp=gpar(fill="#4575b4", col=NA), height=unit(1.5,"cm")),
  annotation_name_side = "left"
)

ht <- Heatmap(coverage,
  name = "Papers",
  col = col_fun,
  cluster_rows = FALSE,
  cluster_columns = FALSE,
  row_names_side = "left",
  column_names_side = "top",
  row_names_gp = gpar(fontsize=9),
  column_names_gp = gpar(fontsize=9),
  cell_fun = function(j,i,x,y,w,h,fill) {
    v <- coverage[i,j]
    grid.text(if(v==0) "" else as.character(v), x, y,
              gp=gpar(fontsize=8, col=if(v >= 60) "white" else if(v >= 20) "white" else "#333333"))
  },
  right_annotation = row_ha,
  top_annotation = col_ha,
  heatmap_legend_param = list(
    title_gp=gpar(fontsize=9),
    labels_gp=gpar(fontsize=8),
    direction="horizontal",
    title_position="topcenter"
  ),
  width = unit(10,"cm"),
  height = unit(12,"cm"),
  row_split = factor(c(rep("Core Backbone",10), rep("",3), rep("Backbone",6)),
                     levels=c("Core Backbone","","Backbone")),
  column_title = "Backbone Parent × Abiotic Stress Literature Matrix",
  column_title_gp = gpar(fontsize=11, fontface="bold")
)

# Export
for (fmt in c("svg","pdf")) {
  fname <- file.path(OUT, paste0("fig2_backbone_stress_heatmap.",fmt))
  if (fmt=="svg") svglite(fname, width=10, height=12, bg="white")
  if (fmt=="pdf") pdf(fname, width=10, height=12, bg="white")
  draw(ht, heatmap_legend_side="bottom", annotation_legend_side="bottom")
  dev.off()
  cat(sprintf("Saved: %s\n", fname))
}
# PNG
png(file.path(OUT,"fig2_backbone_stress_heatmap.png"), width=10, height=12, units="in", res=300, bg="white")
draw(ht, heatmap_legend_side="bottom", annotation_legend_side="bottom")
dev.off()

# ── Figure 3: Gate comparison across paper types ──
df_gates <- data.frame(
  PaperType = rep(c("Physiology","QTL/Genetics","Molecular\nBiology","Agronomy"), each=3),
  Gate = rep(c("Gate 1\nNaming","Gate 2\nValue","Gate 3\nComplete"), 4),
  PassRate = c(100,100,100, 100,86,100, 100,100,100, 100,89,100)
)
df_gates$PaperType <- factor(df_gates$PaperType,
  levels=c("Physiology","QTL/Genetics","Molecular\nBiology","Agronomy"))

p3 <- ggplot(df_gates, aes(x=Gate, y=PassRate, fill=PaperType)) +
  geom_col(position=position_dodge(width=0.8), width=0.6, color="white", linewidth=0.3) +
  scale_fill_manual(values=c("#4575b4","#d73027","#91bfdb","#fc8d59")) +
  scale_y_continuous(limits=c(0,110), breaks=seq(0,100,25), expand=c(0,0)) +
  geom_hline(yintercept=90, linetype="dashed", linewidth=0.4, color="#333333", alpha=0.5) +
  annotate("text", x=2, y=93, label="90% VERIFIED threshold", size=2.5, color="#333333", hjust=0) +
  labs(y="Gate Pass Rate (%)", x="", fill="Paper Type",
       title="FSM Gate Performance by Paper Type",
       subtitle="n=20 ground truth papers; v0.2 with paper-type-adaptive Gate 2") +
  theme_minimal(base_size=9) +
  theme(
    panel.grid.major.x = element_blank(),
    panel.grid.minor = element_blank(),
    legend.position = "bottom",
    legend.title = element_text(size=8),
    legend.text = element_text(size=7),
    plot.title = element_text(face="bold"),
    plot.subtitle = element_text(size=7, color="#666666")
  )

for (fmt in c("svg","pdf")) {
  ggsave(file.path(OUT, paste0("fig3_gate_comparison.",fmt)), p3, width=6, height=4, bg="white")
}
ggsave(file.path(OUT,"fig3_gate_comparison.png"), p3, width=6, height=4, dpi=300, bg="white")
cat(sprintf("Saved: fig3_gate_comparison.*\n"))

cat("\nAll figures generated.\n")
