function result = computeGaussianHeatMap(gridData, sigmaMM, etaTransfer)
%COMPUTEGAUSSIANHEATMAP Diffuse electrical line heat across the surface.
validateattributes(sigmaMM, {'numeric'}, {'scalar','real','finite','positive'});
validateattributes(etaTransfer, {'numeric'}, {'scalar','real','finite','>=',0,'<=',1});
sigmaCells = sigmaMM/gridData.cellSizeMM;
diffusedW = etaTransfer*imgaussfilt(gridData.heatSourceW,sigmaCells,'Padding',0);
result = gridData;
result.P_diffused_cell_W = diffusedW;
result.surfaceHeatFlux_W_m2 = diffusedW/(gridData.cellSizeMM^2)*1e6;
end
