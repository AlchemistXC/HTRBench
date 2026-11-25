function xyMM = pxToPhysicalMM(uvPx, calibration)
%PXTOPHYSICALMM Map rectified pixel coordinates into the physical datum.
validateattributes(uvPx, {'numeric'}, {'2d','ncols',2,'real','finite'});
if ~isa(calibration, 'model.CalibrationSpec')
    error('HTRBench:InvalidCalibration', 'Expected model.CalibrationSpec.');
end
deltaX = (uvPx(:,1) - calibration.originPx(1)) / calibration.pxPerMm;
deltaY = -(uvPx(:,2) - calibration.originPx(2)) / calibration.pxPerMm;
c = cosd(calibration.xAxisAngleDeg);
s = sind(calibration.xAxisAngleDeg);
xyMM = [c*deltaX+s*deltaY, -s*deltaX+c*deltaY];
end
