#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from geometry_msgs.msg import TransformStamped, Point
from visualization_msgs.msg import Marker, MarkerArray
from tf2_ros import TransformException, Buffer, TransformListener
from tf2_ros.static_transform_broadcaster import StaticTransformBroadcaster
from collections import deque

class RVizVisualizer(Node):
    def __init__(self):
        super().__init__('rviz_visualizer')
        
        # Parameters
        self.declare_parameter('odom_frame', 'odom')
        self.declare_parameter('base_frame', 'base_footprint')
        self.declare_parameter('max_points', 100) # Length of the trailing line
        
        self.odom_frame = self.get_parameter('odom_frame').value
        self.base_frame = self.get_parameter('base_frame').value
        self.max_points = self.get_parameter('max_points').value
        
        # TF Buffer & Listener for tracking leg tips
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        
        # Publishers & Subscribers
        self.joint_pub = self.create_publisher(JointState, '/joint_states', 10)
        self.marker_pub = self.create_publisher(MarkerArray, '/tip_trajectories', 10)
        
        self.joint_sub = self.create_subscription(
            JointState, 
            '/joint_commands', 
            self.joint_callback, 
            10
        )
        
        # Static TF Broadcaster (Locked Base)
        self.tf_static_broadcaster = StaticTransformBroadcaster(self)
        self.publish_static_tf()
        
        # Trajectory storage: {prefix: deque of Point}
        self.leg_prefixes = ['rf_', 'rm_', 'rb_', 'lf_', 'lm_', 'lb_']
        self.trajectories = {prefix: deque(maxlen=self.max_points) for prefix in self.leg_prefixes}
        
        # Colors for each leg (RGBA)
        self.colors = [
            [1.0, 0.2, 0.2, 0.8], # Front Right
            [0.2, 1.0, 0.2, 0.8], # Middle Right
            [0.2, 0.2, 1.0, 0.8], # Back Right
            [1.0, 1.0, 0.2, 0.8], # Front Left
            [0.2, 1.0, 1.0, 0.8], # Middle Left
            [1.0, 0.2, 1.0, 0.8], # Back Left
        ]
        
        # Joint Names
        self.joint_names = []
        for prefix in self.leg_prefixes:
            self.joint_names.extend([
                f"{prefix}coxa_joint",
                f"{prefix}coxa_link_to_{prefix}femur_link",
                f"{prefix}femur_link_to_{prefix}tibia_link"
            ])
        self.joint_positions = [0.0] * len(self.joint_names)

        # Timer for trajectory sampling and joint state publishing (50ms / 20Hz)
        self.timer = self.create_timer(0.05, self.timer_callback)
        
        self.get_logger().info("RViz Advanced Visualizer Node Started")
        self.get_logger().info("Skeleton visuals and tip trajectories enabled.")

    def joint_callback(self, msg: JointState):
        """Updates internal joint state from commands."""
        for i, name in enumerate(msg.name):
            if name in self.joint_names:
                idx = self.joint_names.index(name)
                self.joint_positions[idx] = msg.position[i]

    def publish_joint_states(self):
        """Publishes the current joint states."""
        msg = JointState()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.name = self.joint_names
        msg.position = self.joint_positions
        self.joint_pub.publish(msg)

    def timer_callback(self):
        """Tracks tip positions and publishes joint states."""
        self.publish_joint_states()
        
        marker_array = MarkerArray()
        
        for i, prefix in enumerate(self.leg_prefixes):
            tip_frame = f"{prefix}tip_link"
            try:
                # Look up where the tip is relative to the static odom frame
                now = rclpy.time.Time()
                trans = self.tf_buffer.lookup_transform(self.odom_frame, tip_frame, now)
                
                # Create a Point and add to history
                p = Point()
                p.x = trans.transform.translation.x
                p.y = trans.transform.translation.y
                p.z = trans.transform.translation.z
                self.trajectories[prefix].append(p)
                
                # Build Marker for this leg
                marker = Marker()
                marker.header.frame_id = self.odom_frame
                marker.header.stamp = self.get_clock().now().to_msg()
                marker.ns = "trajectories"
                marker.id = i
                marker.type = Marker.LINE_STRIP
                marker.action = Marker.ADD
                
                # Visual appearance
                marker.scale.x = 0.003 # Path thickness
                marker.color.r = self.colors[i][0]
                marker.color.g = self.colors[i][1]
                marker.color.b = self.colors[i][2]
                marker.color.a = self.colors[i][3]
                
                marker.points = list(self.trajectories[prefix])
                
                # Add to array
                marker_array.markers.append(marker)
                
            except (TransformException) as ex:
                # Silently skip if transforms aren't ready yet
                continue
                
        if marker_array.markers:
            self.marker_pub.publish(marker_array)

    def publish_static_tf(self):
        t = TransformStamped()
        t.header.stamp = self.get_clock().now().to_msg()
        t.header.frame_id = self.odom_frame
        t.child_frame_id = self.base_frame
        t.transform.translation.x = 0.0
        t.transform.translation.y = 0.0
        t.transform.translation.z = 0.0
        t.transform.rotation.w = 1.0
        self.tf_static_broadcaster.sendTransform(t)

def main(args=None):
    rclpy.init(args=args)
    node = RVizVisualizer()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

if __name__ == '__main__':
    main()