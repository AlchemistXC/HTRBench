function app = main_HTRBench(varargin)
%MAIN_HTRBENCH Start the programmatic HTRBench desktop application.
root = fileparts(mfilename('fullpath'));
addpath(root);
app = ui.HTRMainApp(varargin{:});
end
