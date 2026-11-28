function result = computeGaussianHeatMap(gridData, sigmaMM, etaTransfer, carrierGrid, mode)
%COMPUTEGAUSSIANHEATMAP Conserve source power within a carrier mask.
validateattributes(sigmaMM, {'numeric'}, {'scalar','real','finite','positive'});
validateattributes(etaTransfer, {'numeric'}, {'scalar','real','finite','>=',0,'<=',1});
if nargin < 4 || isempty(carrierGrid)
    carrierGrid = true(size(gridData.heatSourceW));
end
if nargin < 5 || isempty(mode), mode = "masked"; end
if ~isequal(size(carrierGrid),size(gridData.heatSourceW))
    error('HTRBench:InvalidCarrierMask', ...
        'Carrier grid must match the heat-source grid.');
end
if any(~isfinite(gridData.heatSourceW(:))) || any(gridData.heatSourceW(:) < 0)
    error('HTRBench:InvalidPower','Heat-source grid must be finite and nonnegative.');
end
sigmaCells = sigmaMM/gridData.cellSizeMM;
switch string(mode)
    case "masked"
        carrierGrid = logical(carrierGrid) | gridData.heatSourceW > 0;
        sourceWeights = imgaussfilt(double(carrierGrid),sigmaCells,'Padding',0);
        normalizedSource = gridData.heatSourceW./max(sourceWeights,realmin);
        diffusedW = etaTransfer*double(carrierGrid).* ...
            imgaussfilt(normalizedSource,sigmaCells,'Padding',0);
    case "legacy"
        diffusedW = etaTransfer*imgaussfilt(gridData.heatSourceW, ...
            sigmaCells,'Padding',0);
    otherwise
        error('HTRBench:InvalidThermalData','Unknown diffusion mode.');
end
result = gridData;
result.P_diffused_cell_W = diffusedW;
result.surfaceHeatFlux_W_m2 = diffusedW/(gridData.cellSizeMM^2)*1e6;
result.carrierGrid = logical(carrierGrid);
result.diffusionMode = string(mode);
end
