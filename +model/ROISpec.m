classdef ROISpec
    % Shared copper-plate region in physical millimetres.
    properties
        name = "CopperPlate_40x40"
        shape = "rect"
        centerMM = [0, 0]
        sizeMM = [40, 40]
        angleDeg = 0
        polyVerticesMM = zeros(0, 2)
        ringSizesMM = [50, 60, 80]
    end
    methods
        function obj = ROISpec(varargin)
            if mod(numel(varargin), 2) ~= 0
                error('HTRBench:InvalidArgument', 'ROI properties require name-value pairs.');
            end
            for k = 1:2:numel(varargin)
                key = char(string(varargin{k}));
                if ~isprop(obj, key)
                    error('HTRBench:InvalidArgument', 'Unknown ROI property: %s', key);
                end
                obj.(key) = varargin{k+1};
            end
            obj.validate();
        end
        function validate(obj)
            if ~ismember(string(obj.shape), ["rect","circle","poly"])
                error('HTRBench:InvalidROI', 'ROI shape must be rect, circle or poly.');
            end
            validateattributes(obj.centerMM, {'numeric'}, {'size',[1,2],'real','finite'});
            validateattributes(obj.sizeMM, {'numeric'}, {'size',[1,2],'real','finite','positive'});
            validateattributes(obj.angleDeg, {'numeric'}, {'scalar','real','finite'});
            if string(obj.shape) == "poly"
                if size(obj.polyVerticesMM,1) < 3 || size(obj.polyVerticesMM,2) ~= 2 || ...
                        any(~isfinite(obj.polyVerticesMM(:)))
                    error('HTRBench:InvalidROI', 'Polygon ROI needs at least three finite vertices.');
                end
            end
            if any(~isfinite(obj.ringSizesMM)) || any(obj.ringSizesMM <= 0)
                error('HTRBench:InvalidROI', 'Ring sizes must be positive.');
            end
        end
        function verticesMM = worldVertices(obj)
            %WORLDVERTICES Rotate stored polygon vertices about the ROI center.
            if string(obj.shape) ~= "poly"
                error('HTRBench:InvalidROI', ...
                    'World vertices are only defined for polygon ROIs.');
            end
            obj.validate();
            relative = obj.polyVerticesMM-obj.centerMM;
            c = cosd(obj.angleDeg);
            s = sind(obj.angleDeg);
            verticesMM = [c*relative(:,1)-s*relative(:,2), ...
                s*relative(:,1)+c*relative(:,2)]+obj.centerMM;
        end
    end
end
