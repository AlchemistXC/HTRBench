function uvPx = physicalMMToPx(xyMM, calibration)
%PHYSICALMMTOPX Inverse of pxToPhysicalMM.
validateattributes(xyMM, {'numeric'}, {'2d','ncols',2,'real','finite'});
if ~isa(calibration, 'model.CalibrationSpec')
    error('HTRBench:InvalidCalibration', 'Expected model.CalibrationSpec.');
end
c = cosd(calibration.xAxisAngleDeg);
s = sind(calibration.xAxisAngleDeg);
deltaX = c*xyMM(:,1)-s*xyMM(:,2);
deltaY = s*xyMM(:,1)+c*xyMM(:,2);
uvPx = [calibration.originPx(1)+calibration.pxPerMm*deltaX, ...
    calibration.originPx(2)-calibration.pxPerMm*deltaY];
end
