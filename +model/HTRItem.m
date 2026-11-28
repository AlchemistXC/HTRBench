classdef HTRItem < handle
    % One calibrated heater specimen.
    properties
        id = ""
        name = "Untitled HTR"
        colorRGB = [0.1, 0.45, 0.85]
        selectedForCompare = true
        rawImage = []
        rawCarrierMask = []
        rectifiedImage = []
        carrierMask = []
        carrierSizeMM = [NaN, NaN]
        wireMask = []
        nonHeatingMask = []
        padMask = []
        calibration = model.CalibrationSpec()
        wireGraph = model.WireGraph()
        wireGraphDirty = false
        circuit = model.CircuitSpec()
        thermal = model.ThermalData()
    end
    methods
        function obj = HTRItem(name)
            if nargin >= 1, obj.name = string(name); end
            obj.id = "HTR_" + string(randi(intmax('uint32')));
        end
        function validate(obj)
            if strlength(string(obj.name)) == 0
                error('HTRBench:InvalidItem', 'HTR name cannot be empty.');
            end
            validateattributes(obj.colorRGB, {'numeric'}, {'size',[1,3],'>=',0,'<=',1});
            obj.calibration.validate();
            obj.wireGraph.validate();
            obj.circuit.validate();
            obj.thermal.validate();
            if ~isempty(obj.rectifiedImage)
                imageShape = [size(obj.rectifiedImage,1),size(obj.rectifiedImage,2)];
                masks = {'carrierMask','wireMask','nonHeatingMask','padMask'};
                for k = 1:numel(masks)
                    values = obj.(masks{k});
                    if ~isempty(values) && ~isequal(size(values),imageShape)
                        error('HTRBench:InvalidItem', ...
                            '%s size must match the rectified image.',masks{k});
                    end
                end
            end
            if ~isempty(obj.rawCarrierMask) && ~isempty(obj.rawImage) && ...
                    ~isequal(size(obj.rawCarrierMask), ...
                    [size(obj.rawImage,1),size(obj.rawImage,2)])
                error('HTRBench:InvalidItem', ...
                    'Raw carrier mask size must match the source image.');
            end
        end
        function rebuildTopology(obj)
            if ~obj.wireGraphDirty, return; end
            if isempty(obj.wireMask) || ~obj.calibration.isCalibrated
                error('HTRBench:MissingMask', ...
                    'Calibrate the HTR and extract a wire mask before rebuilding topology.');
            end
            obj.wireGraph = vision.skeletonToWireGraph(obj.wireMask, ...
                obj.calibration,obj.nonHeatingMask);
            obj.wireGraphDirty = false;
        end
    end
end
