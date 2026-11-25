function metrics = evaluateROIMetrics(item, roi, temperatureC, voltageV)
%EVALUATEROIMETRICS Clip heating lines and report electrical and thermal ROI metrics.
if nargin < 3 || isempty(temperatureC), temperatureC = item.circuit.T_ref_C; end
if nargin < 4 || isempty(voltageV), voltageV = item.circuit.V_rated_V; end
roi.validate();
state = physics.electricalState(item.wireGraph,item.circuit,temperatureC,voltageV);
edgeCount = numel(item.wireGraph.edges);
edgeLengthROI = zeros(edgeCount,1);
wireEntryCount = 0;
quadrantPowerW = zeros(1,4);
nearestMM = Inf;
ringLengthMM = zeros(numel(roi.ringSizesMM),1);
ringPowerW = zeros(size(ringLengthMM));
for edgeIndex = 1:edgeCount
    edge = item.wireGraph.edges(edgeIndex);
    if ~edge.isHeating || edge.lengthMM <= 0, continue; end
    midpoints = zeros(0,2);
    subLengths = zeros(0,1);
    for segment = 1:size(edge.ptsMM,1)-1
        first = edge.ptsMM(segment,:);
        last = edge.ptsMM(segment+1,:);
        delta = last-first;
        segmentLength = norm(delta);
        if segmentLength <= 0, continue; end
        count = max(1,ceil(segmentLength/0.25));
        fractions = ((1:count)-0.5)'/count;
        midpoints = [midpoints;first+fractions*delta]; %#ok<AGROW>
        subLengths = [subLengths;repmat(segmentLength/count,count,1)]; %#ok<AGROW>
        centerDelta = roi.centerMM-first;
        projection = max(0,min(1,dot(centerDelta,delta)/dot(delta,delta)));
        nearestMM = min(nearestMM,norm(first+projection*delta-roi.centerMM));
    end
    if isempty(subLengths), continue; end
    inside = physics.pointInROI(midpoints,roi);
    entrySequence = [false;inside];
    wireEntryCount = wireEntryCount+sum(diff(double(entrySequence)) == 1);
    edgeLengthROI(edgeIndex) = sum(subLengths(inside));
    subPowerW = subLengths/edge.lengthMM*state.edgePowerW(edgeIndex);
    inPowerW = subPowerW(inside);
    delta = midpoints(inside,:)-roi.centerMM;
    c = cosd(roi.angleDeg);
    s = sind(roi.angleDeg);
    xLocal = c*delta(:,1)+s*delta(:,2);
    yLocal = -s*delta(:,1)+c*delta(:,2);
    right = double(xLocal > 1e-9)+0.5*double(abs(xLocal) <= 1e-9);
    up = double(yLocal > 1e-9)+0.5*double(abs(yLocal) <= 1e-9);
    quadrantPowerW = quadrantPowerW + [sum(inPowerW.*right.*up), ...
        sum(inPowerW.*(1-right).*up), ...
        sum(inPowerW.*(1-right).*(1-up)), ...
        sum(inPowerW.*right.*(1-up))];
    for ringIndex = 1:numel(roi.ringSizesMM)
        ringROI = roi;
        ringSize = roi.ringSizesMM(ringIndex);
        if string(roi.shape) == "poly"
            ratio = ringSize/max(roi.sizeMM);
            ringROI.polyVerticesMM = roi.centerMM + ...
                ratio*(roi.polyVerticesMM-roi.centerMM);
        else
            ringROI.sizeMM = [ringSize,ringSize];
        end
        ringInside = physics.pointInROI(midpoints,ringROI);
        ringLengthMM(ringIndex) = ringLengthMM(ringIndex)+sum(subLengths(ringInside));
        ringPowerW(ringIndex) = ringPowerW(ringIndex)+sum(subPowerW(ringInside));
    end
end
edgeLengths = [item.wireGraph.edges.lengthMM]';
positive = edgeLengths > 0;
fractions = zeros(edgeCount,1);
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
gridData = vision.computeLineDensityGrid(item.wireGraph,item.calibration,1,state.edgePowerW);
heatMap = physics.computeGaussianHeatMap(gridData,item.thermal.sigma_mm, ...
    item.thermal.eta_transfer);
[xGrid,yGrid] = meshgrid(gridData.xMM,gridData.yMM);
gridInside = physics.pointInROI([xGrid(:),yGrid(:)],roi);
gridInside = reshape(gridInside,size(xGrid));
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
    ringLengthMM-sum(edgeLengthROI), ...
    ringPowerW-powerROIW, ...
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
