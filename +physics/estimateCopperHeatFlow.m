function result = estimateCopperHeatFlow(thermal)
%ESTIMATECOPPERHEATFLOW Infer copper uptake from measured temperature.
if isempty(thermal.t_s) || isempty(thermal.T_cu_C)
    error('HTRBench:InvalidThermalData', 'Copper temperature logger data are required.');
end
if ~isfinite(thermal.m_cu_kg) || thermal.m_cu_kg <= 0 || ...
        ~isfinite(thermal.R_loss_K_W) || thermal.R_loss_K_W <= 0
    error('HTRBench:InvalidThermalData', ...
        'Copper mass and cooling resistance must be calibrated.');
end
timeS = thermal.t_s(:);
temperatureC = thermal.T_cu_C(:);
sampleCount = numel(timeS);
window = min(9,2*floor((sampleCount-1)/2)+1);
intervals = diff(timeS);
uniformTime = max(abs(intervals-median(intervals))) <= ...
    1e-3*median(intervals);
if window >= 5 && exist('sgolayfilt','file') == 2 && ...
        license('test','Signal_Toolbox') && uniformTime
    smoothC = sgolayfilt(temperatureC,2,window);
else
    smoothC = zeros(size(temperatureC));
    halfWindow = floor(window/2);
    for k = 1:sampleCount
        indices = max(1,k-halfWindow):min(sampleCount,k+halfWindow);
        degree = min(2,numel(indices)-1);
        coefficients = polyfit(timeS(indices)-timeS(k), ...
            temperatureC(indices),degree);
        smoothC(k) = polyval(coefficients,0);
    end
end
rateCPerS = gradient(smoothC,timeS);
ambientC = thermal.T_amb_C;
if isscalar(ambientC), ambientC = repmat(ambientC,sampleCount,1); end
heatW = thermal.m_cu_kg*thermal.cp_cu_J_kgK.*rateCPerS + ...
    (smoothC-ambientC(:))/thermal.R_loss_K_W;
result = struct('t_s',timeS,'T_cu_smoothed_C',smoothC, ...
    'dT_cu_dt_C_s',rateCPerS,'Q_Cu_W',heatW);
end
