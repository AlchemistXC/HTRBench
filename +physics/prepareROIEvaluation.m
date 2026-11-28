function prepared = prepareROIEvaluation(item, temperatureC, voltageV)
%PREPAREROIEVALUATION Build ROI-independent electrical and surface fields.
if nargin < 2 || isempty(temperatureC), temperatureC = item.circuit.T_ref_C; end
if nargin < 3 || isempty(voltageV), voltageV = item.circuit.V_rated_V; end
if item.wireGraphDirty
    error('HTRBench:StaleTopology', ...
        'Edited wire mask requires a topology rebuild before analysis.');
end
state = physics.electricalState(item.wireGraph,item.circuit,temperatureC,voltageV);
gridData = vision.computeLineDensityGrid(item.wireGraph,item.calibration,1, ...
    state.edgePowerW);
carrierGrid = true(size(gridData.heatSourceW));
if ~isempty(item.carrierMask)
    [xMM,yMM] = meshgrid(gridData.xMM,gridData.yMM);
    uvPx = vision.physicalMMToPx([xMM(:),yMM(:)],item.calibration);
    values = interp2(double(item.carrierMask),uvPx(:,1),uvPx(:,2), ...
        'nearest',0);
    carrierGrid = reshape(values > 0.5,size(xMM));
end
heatMap = physics.computeGaussianHeatMap(gridData,item.thermal.sigma_mm, ...
    item.thermal.eta_transfer,carrierGrid,item.thermal.diffusionMode);
[xMM,yMM] = meshgrid(gridData.xMM,gridData.yMM);
prepared = struct('state',state,'heatMap',heatMap, ...
    'gridPointsMM',[xMM(:),yMM(:)],'gridSize',size(xMM), ...
    'temperatureC',temperatureC,'voltageV',voltageV,'itemID',item.id);
end
