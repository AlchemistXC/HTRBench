function result = compareHTRs(project, temperatureC, mode, tEndS)
%COMPAREHTRS Evaluate a shared physical ROI under three normalization modes.
if nargin < 2 || isempty(temperatureC), temperatureC = 20; end
if nargin < 3 || isempty(mode), mode = project.normalizationMode; end
if nargin < 4, tEndS = []; end
mode = string(mode);
if ~ismember(mode, ["rated_20C","matched_instant_power","matched_total_energy"])
    error('HTRBench:InvalidComparison', 'Unknown normalization mode.');
end
items = project.selectedItems();
if isempty(items)
    error('HTRBench:EmptyComparison', 'Select at least one HTR.');
end
itemCount = numel(items);
names = strings(itemCount,1);
lengthMM = zeros(itemCount,1);
resistanceOhm = zeros(itemCount,1);
powerROIW = zeros(itemCount,1);
powerHTRW = zeros(itemCount,1);
diffusedW = zeros(itemCount,1);
copperW = nan(itemCount,1);
energyROIJ = nan(itemCount,1);
energyHTRJ = nan(itemCount,1);
scales = ones(itemCount,1);
metrics = cell(itemCount,1);
timeSeries = cell(itemCount,1);
temperatureGrid = (20:5:100)';
powerROIT = zeros(numel(temperatureGrid),itemCount);
if mode == "matched_total_energy" && isempty(tEndS)
    tEndS = min(arrayfun(@(x) max(x.thermal.t_s),items));
end
for k = 1:itemCount
    item = items(k);
    metric = physics.evaluateROIMetrics(item,project.roi,temperatureC, ...
        item.circuit.V_rated_V);
    metrics{k} = metric;
    if ~isempty(item.thermal.t_s) && ~isempty(item.thermal.V_V)
        series = physics.computePowerVsTime(item.wireGraph,item.circuit, ...
            item.thermal,project.roi,item.calibration);
    else
        series = [];
    end
    names(k) = item.name;
    lengthMM(k) = metric.L_ROI_mm;
    resistanceOhm(k) = metric.R_ROI_ohm;
    switch mode
        case "matched_instant_power"
            scales(k) = project.referencePowerW/metric.P_HTR_W;
        case "matched_total_energy"
            if isempty(series)
                error('HTRBench:InvalidComparison', ...
                    'Matched energy requires logger data for every HTR.');
            end
            if tEndS <= series.t_s(1) || tEndS > series.t_s(end)
                error('HTRBench:InvalidComparison', 'Energy window exceeds logger coverage.');
            end
            inputEnergyJ = interp1(series.t_s,series.E_HTR_J,tEndS);
            scales(k) = project.referencePowerW*tEndS/inputEnergyJ;
            energyROIJ(k) = scales(k)*interp1(series.t_s,series.E_ROI_J,tEndS);
            energyHTRJ(k) = project.referencePowerW*tEndS;
    end
    if ~isempty(series)
        if mode == "matched_instant_power"
            timeScale = project.referencePowerW./max(series.P_HTR_W,eps);
        else
            timeScale = scales(k)*ones(size(series.t_s));
        end
        series.P_ROI_W = series.P_ROI_W.*timeScale;
        series.P_HTR_W = series.P_HTR_W.*timeScale;
        series.E_ROI_J = cumtrapz(series.t_s,series.P_ROI_W);
        series.E_HTR_J = cumtrapz(series.t_s,series.P_HTR_W);
        timeSeries{k} = series;
    end
    powerROIW(k) = metric.P_ROI_W*scales(k);
    powerHTRW(k) = metric.P_HTR_W*scales(k);
    diffusedW(k) = metric.P_diffused_W*scales(k);
    edgeLengths = [item.wireGraph.edges.lengthMM]';
    fractions = zeros(size(edgeLengths));
    positive = edgeLengths > 0;
    fractions(positive) = metric.edgeLengthROI_mm(positive)./edgeLengths(positive);
    for t = 1:numel(temperatureGrid)
        state = physics.electricalState(item.wireGraph,item.circuit, ...
            temperatureGrid(t),item.circuit.V_rated_V);
        value = sum(state.edgePowerW.*fractions);
        if mode == "matched_instant_power"
            value = value*project.referencePowerW/state.P_HTR_W;
        else
            value = value*scales(k);
        end
        powerROIT(t,k) = value;
    end
    if ~isempty(item.thermal.T_cu_C) && isfinite(item.thermal.m_cu_kg) && ...
            isfinite(item.thermal.R_loss_K_W)
        copperEstimate = physics.estimateCopperHeatFlow(item.thermal);
        copperW(k) = copperEstimate.Q_Cu_W(end);
    end
end
summary = table(names,lengthMM,resistanceOhm,powerROIW,powerHTRW, ...
    diffusedW,copperW,energyROIJ,energyHTRJ,scales, ...
    'VariableNames',{'HTR','L_ROI_mm','R_ROI_ohm','P_ROI_W', ...
    'P_HTR_W','P_diffused_W','Q_Cu_W','E_ROI_J','E_HTR_J','Scale'});
summary.wireEntryCount = cellfun(@(value) value.wireEntryCount,metrics);
summary.eta_ROI_pct = cellfun(@(value) value.eta_ROI_pct,metrics);
summary.powerDensity_W_cm2 = ...
    cellfun(@(value) value.powerDensity_W_cm2,metrics).*scales;
summary.powerDensity_W_m2 = ...
    cellfun(@(value) value.powerDensity_W_m2,metrics).*scales;
summary.d_min_mm = cellfun(@(value) value.d_min_mm,metrics);
summary.CV_internal = cellfun(@(value) value.CV_internal,metrics);
summary.LR_diff_pct = cellfun(@(value) value.LR_diff_pct,metrics);
summary.TB_diff_pct = cellfun(@(value) value.TB_diff_pct,metrics);
for quadrant = 1:4
    fieldName = sprintf('Q%d_ROI_W',quadrant);
    summary.(fieldName) = ...
        cellfun(@(value) value.quadrantPower_W(quadrant),metrics).*scales;
end
for ringIndex = 1:numel(project.roi.ringSizesMM)
    ringName = matlab.lang.makeValidName( ...
        sprintf('Ring_%gmm',project.roi.ringSizesMM(ringIndex)));
    summary.([ringName,'_L_mm']) = ...
        cellfun(@(value) value.ringTable.L_mm(ringIndex),metrics);
    summary.([ringName,'_P_W']) = ...
        cellfun(@(value) value.ringTable.P_W(ringIndex),metrics).*scales;
    summary.([ringName,'_DeltaP_W']) = ...
        cellfun(@(value) value.ringTable.DeltaP_W(ringIndex),metrics).*scales;
end
result = struct('mode',mode,'summary',summary,'metrics',{metrics}, ...
    'timeSeries',{timeSeries},'T_C',temperatureGrid,'P_ROI_T_W',powerROIT, ...
    'tEnd_s',tEndS);
end
