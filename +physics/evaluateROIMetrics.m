function metrics = evaluateROIMetrics(item, roi, temperatureC, voltageV, prepared)
%EVALUATEROIMETRICS Exact segment clipping with a reusable surface field.
if nargin < 3 || isempty(temperatureC), temperatureC = item.circuit.T_ref_C; end
if nargin < 4 || isempty(voltageV), voltageV = item.circuit.V_rated_V; end
roi.validate();
if item.wireGraphDirty
    error('HTRBench:StaleTopology', ...
        'Edited wire mask requires a topology rebuild before analysis.');
end
if nargin < 5 || isempty(prepared)
    prepared = physics.prepareROIEvaluation(item,temperatureC,voltageV);
elseif prepared.itemID ~= item.id || ...
        prepared.temperatureC ~= temperatureC || prepared.voltageV ~= voltageV
    error('HTRBench:StaleEvaluation', ...
        'Prepared electrical and thermal fields do not match this HTR state.');
end
state = prepared.state;
heatMap = prepared.heatMap;
edgeCount = numel(item.wireGraph.edges);
edgeLengthROI = zeros(edgeCount,1);
wireEntryCount = 0;
quadrantPowerW = zeros(1,4);
nearestMM = Inf;
ringLengthMM = zeros(numel(roi.ringSizesMM),1);
ringPowerW = zeros(size(ringLengthMM));
ringROIs = repmat(roi,numel(roi.ringSizesMM),1);
for ringIndex = 1:numel(roi.ringSizesMM)
    ringSize = roi.ringSizesMM(ringIndex);
    if string(roi.shape) == "poly"
        ratio = ringSize/max(roi.sizeMM);
        ringROIs(ringIndex).polyVerticesMM = roi.centerMM + ...
            ratio*(roi.polyVerticesMM-roi.centerMM);
    else
        ringROIs(ringIndex).sizeMM = [ringSize,ringSize];
    end
end
for edgeIndex = 1:edgeCount
    edge = item.wireGraph.edges(edgeIndex);
    if ~edge.isHeating || edge.lengthMM <= 0, continue; end
    powerPerMM = state.edgePowerW(edgeIndex)/edge.lengthMM;
    insideFromPrevious = false;
    for segmentIndex = 1:size(edge.ptsMM,1)-1
        first = edge.ptsMM(segmentIndex,:);
        last = edge.ptsMM(segmentIndex+1,:);
        delta = last-first;
        segmentLength = norm(delta);
        if segmentLength <= 0, continue; end
        centerDelta = roi.centerMM-first;
        projection = max(0,min(1,dot(centerDelta,delta)/dot(delta,delta)));
        nearestMM = min(nearestMM,norm(first+projection*delta-roi.centerMM));
        intervals = physics.clipSegmentToROI(first,last,roi);
        for intervalIndex = 1:size(intervals,1)
            if intervalIndex > 1 || ~insideFromPrevious || ...
                    intervals(intervalIndex,1) > 1e-11
                wireEntryCount = wireEntryCount+1;
            end
            fraction = diff(intervals(intervalIndex,:));
            edgeLengthROI(edgeIndex) = edgeLengthROI(edgeIndex)+ ...
                segmentLength*fraction;
            quadrantPowerW = quadrantPowerW + quadrantContributions( ...
                first,delta,roi,intervals(intervalIndex,:), ...
                segmentLength*powerPerMM);
        end
        insideFromPrevious = ~isempty(intervals) && ...
            intervals(end,2) >= 1-1e-11;
        for ringIndex = 1:numel(ringROIs)
            ringIntervals = physics.clipSegmentToROI(first,last,ringROIs(ringIndex));
            ringLength = segmentLength*sum(ringIntervals(:,2)-ringIntervals(:,1));
            ringLengthMM(ringIndex) = ringLengthMM(ringIndex)+ringLength;
            ringPowerW(ringIndex) = ringPowerW(ringIndex)+ringLength*powerPerMM;
        end
    end
end
edgeLengths = [item.wireGraph.edges.lengthMM]';
fractions = zeros(edgeCount,1);
positive = edgeLengths > 0;
fractions(positive) = edgeLengthROI(positive)./edgeLengths(positive);
resistanceROIOhm = sum(state.edgeResistanceOhm.*fractions);
powerROIW = sum(state.edgePowerW.*fractions);
switch string(roi.shape)
    case "rect"
        areaMM2 = prod(roi.sizeMM);
    case "circle"
        areaMM2 = pi*(roi.sizeMM(1)/2)^2;
    case "poly"
        areaMM2 = polyarea(roi.polyVerticesMM(:,1),roi.polyVerticesMM(:,2));
end
gridInside = physics.pointInROI(prepared.gridPointsMM,roi);
gridInside = reshape(gridInside,prepared.gridSize);
diffusedROIW = sum(heatMap.P_diffused_cell_W(gridInside));
localFlux = heatMap.surfaceHeatFlux_W_m2(gridInside);
if isempty(localFlux) || mean(localFlux) <= 0
    uniformityCV = NaN;
else
    uniformityCV = std(localFlux)/mean(localFlux);
end
if powerROIW > 0
    leftRightPct = 100*(quadrantPowerW(1)+quadrantPowerW(4)- ...
        quadrantPowerW(2)-quadrantPowerW(3))/powerROIW;
    topBottomPct = 100*(quadrantPowerW(1)+quadrantPowerW(2)- ...
        quadrantPowerW(3)-quadrantPowerW(4))/powerROIW;
else
    leftRightPct = NaN;
    topBottomPct = NaN;
end
ringTable = table(roi.ringSizesMM(:),ringLengthMM,ringPowerW, ...
    ringLengthMM-sum(edgeLengthROI),ringPowerW-powerROIW, ...
    'VariableNames',{'RingSize_mm','L_mm','P_W','DeltaL_mm','DeltaP_W'});
metrics = struct('L_ROI_mm',sum(edgeLengthROI), ...
    'wireEntryCount',wireEntryCount,'R_ROI_ohm',resistanceROIOhm, ...
    'P_ROI_W',powerROIW,'P_HTR_W',state.P_HTR_W, ...
    'eta_ROI_pct',100*powerROIW/max(state.P_HTR_W,eps), ...
    'powerDensity_W_cm2',100*powerROIW/areaMM2, ...
    'powerDensity_W_m2',1e6*powerROIW/areaMM2, ...
    'ringTable',ringTable,'d_min_mm',nearestMM, ...
    'quadrantPower_W',quadrantPowerW, ...
    'LR_diff_pct',leftRightPct,'TB_diff_pct',topBottomPct, ...
    'CV_internal',uniformityCV,'P_diffused_W',diffusedROIW, ...
    'Q_Cu_W',NaN,'edgeLengthROI_mm',edgeLengthROI, ...
    'areaMM2',areaMM2,'heatMap',heatMap);
end

function powerW = quadrantContributions(first,delta,roi,interval,segmentPowerW)
angleCos = cosd(roi.angleDeg);
angleSin = sind(roi.angleDeg);
transform = [angleCos,angleSin;-angleSin,angleCos];
startLocal = (transform*(first-roi.centerMM)')';
deltaLocal = (transform*delta')';
parameters = interval;
for axisIndex = 1:2
    if abs(deltaLocal(axisIndex)) > eps
        crossing = -startLocal(axisIndex)/deltaLocal(axisIndex);
        if crossing > interval(1)+1e-12 && crossing < interval(2)-1e-12
            parameters(end+1) = crossing; %#ok<AGROW>
        end
    end
end
parameters = sort(parameters);
powerW = zeros(1,4);
for k = 1:numel(parameters)-1
    fraction = parameters(k+1)-parameters(k);
    midpoint = startLocal+0.5*(parameters(k)+parameters(k+1))*deltaLocal;
    right = double(midpoint(1)>1e-10)+0.5*double(abs(midpoint(1))<=1e-10);
    up = double(midpoint(2)>1e-10)+0.5*double(abs(midpoint(2))<=1e-10);
    portionW = segmentPowerW*fraction;
    powerW = powerW + portionW*[right*up,(1-right)*up, ...
        (1-right)*(1-up),right*(1-up)];
end
end
