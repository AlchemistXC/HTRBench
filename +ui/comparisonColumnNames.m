function labels = comparisonColumnNames(variableNames)
%COMPARISONCOLUMNNAMES Localize table headings without changing CSV fields.
names = string(variableNames);
labels = cell(size(names));
for k = 1:numel(names)
    switch names(k)
        case "HTR", label = "HTR";
        case "L_ROI_mm", label = "ROI内線長 (mm)";
        case "R_ROI_ohm", label = "ROI抵抗 (Ω)";
        case "P_ROI_W", label = "P_ROI (W)";
        case "P_HTR_W", label = "全体出力 (W)";
        case "P_diffused_W", label = "P_diffused (W)";
        case "Q_Cu_W", label = "Q_Cu (W)";
        case "E_ROI_J", label = "ROI累積電熱 (J)";
        case "E_HTR_J", label = "全体入力エネルギー (J)";
        case "Scale", label = "正規化係数";
        case "wireEntryCount", label = "通過線数";
        case "eta_ROI_pct", label = "局所出力比 (%)";
        case "powerDensity_W_cm2", label = "面積当たり出力 (W/cm²)";
        case "powerDensity_W_m2", label = "面積当たり出力 (W/m²)";
        case "d_min_mm", label = "最近線距離 (mm)";
        case "CV_internal", label = "内部 CV";
        case "LR_diff_pct", label = "左右差 (%)";
        case "TB_diff_pct", label = "上下差 (%)";
        otherwise
            quadrant = regexp(char(names(k)),'^Q([1-4])_ROI_W$', ...
                'tokens','once');
            ring = regexp(char(names(k)), ...
                '^Ring_(.+)mm_(L_mm|P_W|DeltaP_W)$','tokens','once');
            if ~isempty(quadrant)
                label = "第" + string(quadrant{1}) + "象限 (W)";
            elseif ~isempty(ring)
                switch string(ring{2})
                    case "L_mm", suffix = "線長 (mm)";
                    case "P_W", suffix = "出力 (W)";
                    otherwise, suffix = "出力増分 (W)";
                end
                label = "周辺 " + string(ring{1}) + " mm " + suffix;
            else
                label = names(k);
            end
    end
    labels{k} = char(label);
end
end
