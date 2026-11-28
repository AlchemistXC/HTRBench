classdef CalibrationSpec
    % Geometric calibration and the shared physical datum.
    properties
        movingPtsPx = zeros(0, 2)
        referencePairsPx = zeros(0, 2)
        referenceDistancesMM = zeros(0, 2)
        method = "projective"
        scaleMismatchPct = NaN
        outputOffsetPx = [0,0]
        rectifiedSizePx = [NaN,NaN]
        widthMM = 150
        heightMM = 150
        pxPerMm = 4
        originPx = [NaN, NaN]
        xAxisAngleDeg = 0
        tform = []
        isCalibrated = false
    end
    methods
        function obj = CalibrationSpec(varargin)
            if mod(numel(varargin), 2) ~= 0
                error('HTRBench:InvalidArgument', 'Calibration properties require name-value pairs.');
            end
            for k = 1:2:numel(varargin)
                key = char(string(varargin{k}));
                if ~isprop(obj, key)
                    error('HTRBench:InvalidArgument', 'Unknown calibration property: %s', key);
                end
                obj.(key) = varargin{k+1};
            end
            if any(isnan(obj.originPx))
                obj.originPx = [obj.widthMM, obj.heightMM] .* obj.pxPerMm ./ 2;
            end
            obj.validate();
        end
        function validate(obj)
            validateattributes(obj.widthMM, {'numeric'}, {'scalar','real','finite','positive'});
            validateattributes(obj.heightMM, {'numeric'}, {'scalar','real','finite','positive'});
            validateattributes(obj.pxPerMm, {'numeric'}, {'scalar','real','finite','positive'});
            validateattributes(obj.originPx, {'numeric'}, {'size',[1,2],'real','finite'});
            validateattributes(obj.xAxisAngleDeg, {'numeric'}, {'scalar','real','finite'});
            validateattributes(obj.outputOffsetPx, {'numeric'}, ...
                {'size',[1,2],'real','finite'});
            validateattributes(obj.rectifiedSizePx, {'numeric'}, ...
                {'size',[1,2],'real'});
            if any(isfinite(obj.rectifiedSizePx)) && ...
                    (any(~isfinite(obj.rectifiedSizePx)) || ...
                    any(obj.rectifiedSizePx <= 0))
                error('HTRBench:InvalidCalibration', ...
                    'Rectified image size must be positive and finite.');
            end
            if ~isempty(obj.movingPtsPx)
                validateattributes(obj.movingPtsPx, {'numeric'}, {'size',[4,2],'real','finite'});
            end
            if ~ismember(string(obj.method),["projective","scale"])
                error('HTRBench:InvalidCalibration', 'Unknown calibration method.');
            end
            if ~isempty(obj.referencePairsPx)
                validateattributes(obj.referencePairsPx, {'numeric'}, ...
                    {'size',[4,2],'real','finite'});
            end
            if ~isempty(obj.referenceDistancesMM)
                validateattributes(obj.referenceDistancesMM, {'numeric'}, ...
                    {'size',[1,2],'real','finite','positive'});
            end
            if obj.isCalibrated && string(obj.method) == "projective" && ...
                    isempty(obj.movingPtsPx)
                error('HTRBench:InvalidCalibration', 'Four source corners are required.');
            end
            if obj.isCalibrated && string(obj.method) == "scale" && ...
                    (isempty(obj.referencePairsPx) || isempty(obj.referenceDistancesMM))
                error('HTRBench:InvalidCalibration', 'Two measured segments are required.');
            end
        end
    end
end
