function preview = previewROIMetrics(item,roi,prepared)
%PREVIEWROIMETRICS Return only moving-ROI values from prepared fields.
if item.wireGraphDirty || prepared.itemID ~= item.id
    error('HTRBench:StaleEvaluation','ROI preview requires current HTR fields.');
end
roi.validate();
edgeLengthMM = physics.edgeLengthInROI(item.wireGraph,roi);
lengths = [item.wireGraph.edges.lengthMM]';
fractions = zeros(size(lengths));
positive = lengths > 0;
fractions(positive) = edgeLengthMM(positive)./lengths(positive);
lengthMM = sum(edgeLengthMM);
powerW = sum(prepared.state.edgePowerW.*fractions);
inside = physics.pointInROI(prepared.gridPointsMM,roi);
diffusedW = sum(prepared.heatMap.P_diffused_cell_W(inside));
preview = struct('L_ROI_mm',lengthMM,'P_ROI_W',powerW, ...
    'P_diffused_W',diffusedW);
end
